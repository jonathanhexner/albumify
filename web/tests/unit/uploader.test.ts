// ut_Uploader: the upload's checks, resume and retry (spec-122 R4, T3.1). Limits come from the service's own copy
// (web/contract/limits.json, configs/public.yaml), never from numbers typed here.
import { describe, expect, it } from "vitest";

import limitsJson from "@/contract/limits.json";
import {
  RENEW_MARGIN_MS, SESSION_KEY, SendError, UploadSession, Uploader, checkFiles,
  type KeyValue, type PickedFile, type SendJob, type SessionData, type Transport,
} from "@/lib/uploader";
import type { Resigned, SignedFile, UploadLimits, Usage } from "@/lib/types";

const LIMITS = limitsJson as UploadLimits;
const MB = 1024 * 1024;
const T0 = Date.parse("2027-01-02T10:00:00Z");

function pick(name: string, size = 2 * MB, type = "image/jpeg", lastModified = T0): PickedFile {
  return { name, size, type, lastModified };
}

const usage = (albums: number, photos: number): Usage => ({
  albums_used: albums, albums_limit: 3, photos_used: photos, photos_limit: 3000, resets_on: "2027-02-01",
});

describe("checkFiles", () => {
  it("accepts the service's types with the content type it signs for (HEIC from a browser that says nothing)", () => {
    const out = checkFiles([pick("a.JPG"), pick("b.heic", MB, "")], LIMITS, usage(0, 0));
    expect(out.accepted.map((a) => a.contentType)).toEqual(["image/jpeg", "image/heic"]);
    expect(out.blocker).toBeNull();
    expect(out.bytes).toBe(3 * MB);
  });

  it("gives each refused file its own reason and keeps the rest", () => {
    const out = checkFiles([
      pick("clip.mov", MB, "video/quicktime"),
      pick("odd.jpg", MB, "image/png"),
      pick("zero.jpg", 0),
      pick("huge.jpg", (LIMITS.max_file_mb + 1) * MB),
      pick("ok.jpg"),
      pick("ok.jpg"),
    ], LIMITS, usage(0, 0));
    expect(out.refused.map((r) => `${r.file.name}:${r.reason}`)).toEqual([
      "clip.mov:type", "odd.jpg:mismatch", "zero.jpg:empty", "huge.jpg:too_big", "ok.jpg:duplicate",
    ]);
    expect(out.accepted).toHaveLength(1);
  });

  it("blocks the whole upload past the per-upload count, and when none is left", () => {
    const many = Array.from({ length: LIMITS.max_photos + 1 }, (_, i) => pick(`p${i}.jpg`, 1000));
    expect(checkFiles(many, LIMITS, null).blocker).toBe("too_many");
    expect(checkFiles([pick("x.gif", 1, "image/gif")], LIMITS, null).blocker).toBe("nothing");
  });

  it("blocks when the month's albums or photos would run out", () => {
    expect(checkFiles([pick("a.jpg")], LIMITS, usage(3, 0)).blocker).toBe("month_albums");
    expect(checkFiles([pick("a.jpg"), pick("b.jpg")], LIMITS, usage(1, 2999)).blocker).toBe("month_photos");
  });
});

class MemoryStore implements KeyValue {
  map = new Map<string, string>();
  getItem(k: string) { return this.map.get(k) ?? null; }
  setItem(k: string, v: string) { this.map.set(k, v); }
  removeItem(k: string) { this.map.delete(k); }
}

function sessionData(n: number, expiresAt = "2027-01-02T13:00:00Z"): SessionData {
  return {
    uploadId: "up-1", name: "Rome", expiresAt, chosen: n, refused: 0, sent: [],
    files: Array.from({ length: n }, (_, i) => ({ name: `p${i}.jpg`, size: 100 + i, lastModified: T0 })),
  };
}

describe("UploadSession", () => {
  it("survives a reload: the same photos picked again are matched by name, size and date; only missing ones go", () => {
    const store = new MemoryStore();
    const first = new UploadSession(sessionData(4), store);
    first.save();
    first.markSent(0);
    first.markSent(2);
    const again = UploadSession.load(store)!;
    expect(again.missing()).toEqual([1, 3]);
    const picked = [pick("p1.jpg", 101), pick("p3.jpg", 103, "image/jpeg", T0 + 1), pick("p0.jpg", 100)];
    expect([...again.match(picked).keys()]).toEqual([1]);   // p3 has another date, p0 was sent
  });

  it("is forgotten on clear, and a broken entry loads as nothing", () => {
    const store = new MemoryStore();
    new UploadSession(sessionData(1), store).clear();
    expect(UploadSession.load(store)).toBeNull();
    store.setItem(SESSION_KEY, JSON.stringify({ hello: 1 }));
    expect(UploadSession.load(store)).toBeNull();
  });
});

/** A storage stand-in: answers per url from a script of outcomes, then 200. */
class FakeStorage implements Transport {
  puts: string[] = [];
  inFlight = 0;
  most = 0;

  constructor(private readonly script: Record<string, number[]> = {}) {}

  async put(url: string, _file: Blob, contentType: string, onBytes: (n: number) => void) {
    this.inFlight += 1;
    this.most = Math.max(this.most, this.inFlight);
    await new Promise((r) => setTimeout(r, 1));
    this.inFlight -= 1;
    this.puts.push(`${url} ${contentType}`);
    const status = this.script[url]?.shift();
    if (status !== undefined) throw new SendError(status);
    onBytes(1);
  }
}

function links(n: number, tag = "v1"): Map<number, SignedFile> {
  return new Map(Array.from({ length: n }, (_, i) => [i, { name: `p${i}.jpg`, url: `${tag}/${i}`, content_type: "image/jpeg" }]));
}

function job(n: number, overrides: Partial<SendJob> = {}) {
  const session = new UploadSession(sessionData(n), new MemoryStore());
  const resigned: number[][] = [];
  const base: SendJob = {
    session,
    files: new Map(Array.from({ length: n }, (_, i) => [i, new Blob([new Uint8Array(100 + i)])])),
    links: links(n),
    resign: async (missing): Promise<Resigned> => {
      resigned.push(missing);
      return { expires_at: "2027-01-02T16:00:00Z", files: missing.map((i) => ({ index: i, name: `p${i}.jpg`, url: `v2/${i}`, content_type: "image/jpeg" })) };
    },
    onProgress: () => {},
  };
  return { job: { ...base, ...overrides }, session, resigned };
}

const fast = { sleep: async () => {}, now: () => T0 };

describe("Uploader", () => {
  it("sends several at a time with the exact content type, and reports the count up to the total", async () => {
    const storage = new FakeStorage();
    const seen: number[] = [];
    const { job: j, session } = job(10, { onProgress: (p) => seen.push(p.sent) });
    expect(await new Uploader(storage, { ...fast, parallel: 3 }).send(j)).toEqual([]);
    expect(session.missing()).toEqual([]);
    expect(storage.most).toBe(3);
    expect(storage.puts.every((p) => p.endsWith(" image/jpeg"))).toBe(true);
    expect(Math.max(...seen)).toBe(10);
  });

  it("retries a failed file, and gives it up after the retries", async () => {
    const storage = new FakeStorage({ "v1/0": [500, 0], "v1/1": [500, 500, 500, 500] });
    const { job: j, session } = job(2);
    expect(await new Uploader(storage, { ...fast, retries: 3 }).send(j)).toEqual([1]);
    expect(session.missing()).toEqual([1]);
    expect(storage.puts.filter((p) => p.startsWith("v1/1"))).toHaveLength(4);
  });

  it("asks for a new link when storage says the old one expired (403), then sends on it", async () => {
    const storage = new FakeStorage({ "v1/1": [403] });
    const { job: j, resigned } = job(3);
    expect(await new Uploader(storage, fast).send(j)).toEqual([]);
    expect(resigned).toEqual([[1]]);
    expect(storage.puts).toContain("v2/1 image/jpeg");
  });

  it("after the phone slept past the links' expiry it renews every missing file before sending", async () => {
    const storage = new FakeStorage();
    const { job: j, session, resigned } = job(3);
    session.markSent(0);
    const late = Date.parse(session.data.expiresAt) - RENEW_MARGIN_MS + 1;
    await new Uploader(storage, { ...fast, now: () => late }).send(j);
    expect(resigned).toEqual([[1, 2]]);
    expect(storage.puts.sort()).toEqual(["v2/1 image/jpeg", "v2/2 image/jpeg"]);
    expect(session.data.expiresAt).toBe("2027-01-02T16:00:00Z");
  });

  it("after a reload (no links kept) it asks for links for the matched files only", async () => {
    const storage = new FakeStorage();
    const { job: j, session, resigned } = job(4, { links: new Map() });
    session.markSent(0);
    j.files.delete(3);                       // not picked again
    await new Uploader(storage, fast).send(j);
    expect(resigned).toEqual([[1, 2]]);
    expect(session.missing()).toEqual([3]);
  });
});
