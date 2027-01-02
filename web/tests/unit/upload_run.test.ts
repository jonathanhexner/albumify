// ut_UploadRun: the upload screen's story without a browser (spec-122 R4): sending starts once the files pass the
// checks, a blocker sends nothing, failures pause and retry, a reload resumes with the same photos, cancel counts
// nothing, a name changed while sending goes with complete.
import { describe, expect, it } from "vitest";

import limitsJson from "@/contract/limits.json";
import { UploadRun, tripName, type Answer, type MadeSummary, type RunDeps, type RunView } from "@/lib/upload_run";
import { SESSION_KEY, SendError, type KeyValue, type Transport } from "@/lib/uploader";
import type { FileSpec, UploadLimits, UploadTicket, Usage } from "@/lib/types";

const LIMITS = limitsJson as UploadLimits;
const DAY0 = Date.parse("2025-06-03T09:00:00Z");
const usage: Usage = { albums_used: 0, albums_limit: 3, photos_used: 0, photos_limit: 3000, resets_on: "2027-02-01" };

function photo(name: string, lastModified = DAY0, bytes = 10): File {
  return new File([new Uint8Array(bytes)], name, { type: name.endsWith(".mov") ? "video/quicktime" : "image/jpeg", lastModified });
}

class Store implements KeyValue {
  map = new Map<string, string>();
  getItem(k: string) { return this.map.get(k) ?? null; }
  setItem(k: string, v: string) { this.map.set(k, v); }
  removeItem(k: string) { this.map.delete(k); }
}

class Storage implements Transport {
  down = false;
  puts: string[] = [];
  async put(url: string) {
    if (this.down) throw new SendError(0);
    this.puts.push(url);
  }
}

function deps(store = new Store(), storage = new Storage()) {
  const views: RunView[] = [];
  const made: { id: string; summary: MadeSummary }[] = [];
  const finished: (string | null)[] = [];
  const started: FileSpec[][] = [];
  const d: RunDeps = {
    async start(files, name): Promise<Answer<UploadTicket>> {
      started.push(files);
      return { ok: true, value: {
        upload_id: "up-1", n_photos: files.length, total_bytes: 0, expires_at: "2099-01-01T00:00:00Z",
        estimate: { runner: "x", upload_minutes: 1, processing_minutes: 3 },
        files: files.map((f, i) => ({ name: f.name, url: `put/${i}/${name}`, content_type: "image/jpeg" })),
      } };
    },
    async resign(_id, missing) {
      return { ok: true, value: { expires_at: "2099-01-01T00:00:00Z", files: missing.map((i) => ({ index: i, name: "", url: `again/${i}`, content_type: "image/jpeg" })) } };
    },
    async finish(_id, name) {
      finished.push(name);
      return { ok: true, value: { job_id: "job-9", status: "queued" } };
    },
    store, transport: storage,
    made: (id, summary) => made.push({ id, summary }),
    onChange: (v) => views.push(v),
  };
  return { d, views, made, finished, started, store, storage };
}

describe("UploadRun", () => {
  it("sends as soon as the files pass the checks, then makes the album and hands over its counts", async () => {
    const w = deps();
    const run = new UploadRun(w.d, LIMITS, usage);
    await run.choose([photo("a.jpg"), photo("b.jpg", DAY0 + 86_400_000 * 4), photo("clip.mov")]);
    expect(w.started[0].map((f) => f.name)).toEqual(["a.jpg", "b.jpg"]);
    expect(w.storage.puts).toHaveLength(2);
    expect(w.made).toEqual([{ id: "job-9", summary: { chosen: 3, refused: 1, sent: 2, minutes: 3 } }]);
    expect(w.views.map((v) => v.phase)).toContain("finishing");
    expect(w.store.getItem(SESSION_KEY)).toBeNull();           // nothing left to resume
  });

  it("pre-fills the trip name from the photos' dates", () => {
    expect(tripName([photo("a.jpg"), photo("b.jpg", DAY0 + 4 * 86_400_000)])).toBe("3-7 Jun 2025");
    expect(tripName([photo("a.jpg")])).toBe("3 Jun 2025");
    expect(tripName([photo("a.jpg"), photo("b.jpg", Date.parse("2025-07-02T00:00:00Z"))])).toBe("3 Jun - 2 Jul 2025");
  });

  it("a blocker sends nothing", async () => {
    const w = deps();
    const run = new UploadRun(w.d, LIMITS, { ...usage, albums_used: 3 });
    await run.choose([photo("a.jpg")]);
    expect(run.state.phase).toBe("blocked");
    expect(run.state.checked!.blocker).toBe("month_albums");
    expect(w.started).toEqual([]);
  });

  it("pauses when storage can't be reached, and carries on with retry", async () => {
    const w = deps();
    w.storage.down = true;
    const run = new UploadRun({ ...w.d, sleep: async () => {} }, LIMITS, usage);
    await run.choose([photo("a.jpg")]);
    expect(run.state.phase).toBe("paused");
    expect(run.state.failed).toBe(1);
    w.storage.down = false;
    await run.retry();
    expect(w.made).toHaveLength(1);
  });

  it("after a reload it asks for the same photos and sends only the missing ones", async () => {
    const store = new Store();
    store.setItem(SESSION_KEY, JSON.stringify({
      uploadId: "up-1", name: "Rome", expiresAt: "2099-01-01T00:00:00Z", chosen: 3, refused: 0, sent: [0],
      files: [["a.jpg", 10], ["b.jpg", 10], ["c.jpg", 10]].map(([name, size]) => ({ name, size, lastModified: DAY0 })),
    }));
    const w = deps(store);
    const run = new UploadRun(w.d, LIMITS, usage);
    expect(run.state.phase).toBe("resume");
    expect(run.state.name).toBe("Rome");
    await run.choose([photo("a.jpg"), photo("b.jpg")]);            // c.jpg not picked again
    expect(w.storage.puts).toEqual(["again/1"]);
    expect(run.state.phase).toBe("resume");
    expect(run.state.unmatched).toBe(1);
    await run.choose([photo("c.jpg")]);
    expect(w.storage.puts).toEqual(["again/1", "again/2"]);
    expect(w.made[0].summary.sent).toBe(3);
  });

  it("cancel forgets the upload; start over goes back to picking", async () => {
    const store = new Store();
    store.setItem(SESSION_KEY, JSON.stringify({ uploadId: "up-1", name: null, expiresAt: "x", chosen: 1, refused: 0, sent: [], files: [{ name: "a.jpg", size: 1, lastModified: 0 }] }));
    const w = deps(store);
    const run = new UploadRun(w.d, LIMITS, usage);
    run.cancel();
    expect(run.state.phase).toBe("cancelled");
    expect(store.getItem(SESSION_KEY)).toBeNull();
    run.startOver();
    expect(run.state.phase).toBe("pick");
  });

  it("a name changed while sending goes with complete; an unchanged one doesn't", async () => {
    const w = deps();
    const run = new UploadRun(w.d, LIMITS, usage);
    const sending = run.choose([photo("a.jpg")]);
    run.rename("Lisbon with Dana");
    await sending;
    expect(w.finished).toEqual(["Lisbon with Dana"]);
    const w2 = deps();
    await new UploadRun(w2.d, LIMITS, usage).choose([photo("a.jpg")]);
    expect(w2.finished).toEqual([null]);
  });
});
