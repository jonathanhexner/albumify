// ut_Shared: a share link's viewer is sealed off from private data (spec-123 R12), the live source sends no sign-in
// and keeps the token out of every URL (R7), and the tester build's links behave as the service's (R1, R4, R5):
// made and changed with the same token, Best N minus hidden photos, people only when named, ended by turning off,
// expiry or deleting the album.
import { existsSync, readFileSync } from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

import openapi from "@/contract/openapi.json";
import { ApiError } from "@/lib/errors";
import { RecordedFeed } from "@/lib/recorded";
import { ShareRegistry, shareRegistry } from "@/lib/share_registry";
import { LiveShared, RecordedShared, SharedBusy, forwardedHeaders, savedName } from "@/lib/shared";
import { LocalSigner } from "@/lib/signer";
import { tokenOf } from "@/components/SharedAlbum";

const WEB = path.resolve(__dirname, "..", "..");
const ROOT = path.join(__dirname, "fixtures", "recorded");
const ALBUM = "run-alpha";

function resolve(spec: string): string | null {
  if (!spec.startsWith("@/")) return null;
  const base = path.join(WEB, spec.slice(2));
  return [".ts", ".tsx"].map((ext) => base + ext).find((file) => existsSync(file)) ?? null;
}

function reach(entry: string, seen = new Set<string>()): Set<string> {
  const source = readFileSync(entry, "utf-8");
  for (const m of source.matchAll(/from\s+["']([^"']+)["']|import\(\s*["']([^"']+)["']\s*\)/g)) {
    const spec = m[1] ?? m[2];
    if (seen.has(spec)) continue;
    seen.add(spec);
    const file = resolve(spec);
    if (file) reach(file, seen);
  }
  return seen;
}

// no album feed (not even the interface), no signed-in client, no session
const PRIVATE = /^@\/lib\/(api|feed|server_feed|recorded|simulator|shelf|consent_gate|consent)$|^@clerk\/|^next\/headers$/;

describe("the share viewer is sealed (R12)", () => {
  it.each(["lib/shared.ts", "app/s/page.tsx", "app/s/open/route.ts", "app/s/save/route.ts", "components/SharedAlbum.tsx"])(
    "%s reaches no feed, no client and no session", (file) => {
      const reached = [...reach(path.join(WEB, file))];
      expect(reached.filter((spec) => PRIVATE.test(spec))).toEqual([]);
    },
  );

  it("the walk follows imports (shared -> signer -> aws4fetch)", () => {
    expect([...reach(path.join(WEB, "lib/shared.ts"))]).toContain("aws4fetch");
  });
});

interface Sent {
  url: string;
  init: RequestInit;
}

function live(status: number, body: unknown = {}) {
  const sent: Sent[] = [];
  const fetcher = (async (url: string, init: RequestInit) => {
    sent.push({ url, init });
    return new Response(JSON.stringify(body), { status });
  }) as unknown as typeof fetch;
  return { source: new LiveShared("https://api.test", fetcher), sent };
}

const TOKEN = "AbCdEfGhIjKlMnOpQrStUvWxYz012345";

describe("LiveShared (R2, R7)", () => {
  it("posts the token in the body, with no sign-in, to routes the service has", async () => {
    const { source, sent } = live(200, { url: "https://r2.test/x" });
    await source.album(TOKEN);
    await source.saveLink(TOKEN, 3);
    const paths = (openapi as unknown as { paths: Record<string, Record<string, unknown>> }).paths;
    for (const { url, init } of sent) {
      expect(url).not.toContain(TOKEN);
      expect(init.method).toBe("POST");
      expect(JSON.stringify(init.headers)).not.toMatch(/authorization/i);
      expect(paths[new URL(url).pathname]?.post).toBeTruthy();
    }
    expect(sent.map((s) => JSON.parse(String(s.init.body)))).toEqual([{ token: TOKEN }, { token: TOKEN, n: 3 }]);
  });

  it("an ended link is null, a busy one SharedBusy, a malformed one never asked", async () => {
    expect(await live(404).source.album(TOKEN)).toBeNull();
    await expect(live(429).source.album(TOKEN)).rejects.toBeInstanceOf(SharedBusy);
    await expect(live(500).source.album(TOKEN)).rejects.toThrow(/500/);
    const { source, sent } = live(200);
    expect(await source.album("bad token!")).toBeNull();
    expect(sent).toEqual([]);
  });
});

describe("the viewer's address goes only with the site key (spec-128 R9)", () => {
  it("sends both headers with a key and an address, neither without the key", async () => {
    expect(forwardedHeaders({ siteKey: "k", viewer: "203.0.113.9" }))
      .toEqual({ "X-Albumify-Site-Key": "k", "X-Albumify-Viewer": "203.0.113.9" });
    expect(forwardedHeaders({ viewer: "203.0.113.9" })).toEqual({});
    expect(forwardedHeaders({ siteKey: "k" })).toEqual({});
    const sent: Sent[] = [];
    const fetcher = (async (url: string, init: RequestInit) => {
      sent.push({ url, init });
      return new Response("{}", { status: 200 });
    }) as unknown as typeof fetch;
    await new LiveShared("https://api.test", fetcher, { siteKey: "k", viewer: "203.0.113.9" }).album(TOKEN);
    expect(sent[0].init.headers).toMatchObject({ "X-Albumify-Viewer": "203.0.113.9" });
  });
});

describe("the viewer reads the token after the # (R11)", () => {
  it("decodes it, and treats broken percent-encoding as no token", () => {
    expect(tokenOf(`#${TOKEN}`)).toBe(TOKEN);
    expect(tokenOf("#%E0%A4%A")).toBe("");
    expect(tokenOf("")).toBe("");
  });
});

describe("savedName (R8)", () => {
  it("names a photo by its date, never its file name", () => {
    expect(savedName({ n: 1, taken_at: "2025-08-22T19:57:16" })).toBe("20250822_195716.jpg");
    expect(savedName({ n: 7, taken_at: null })).toBe("photo_07.jpg");
  });
});

function tester() {
  const clock = { t: Date.parse("2027-01-02T10:00:00Z") };
  const registry = shareRegistry();
  registry.clear();
  const feed = new RecordedFeed(ROOT, new LocalSigner(), { now: () => clock.t });
  const viewer = new RecordedShared(ROOT, new LocalSigner(), registry, () => clock.t);
  return { feed, viewer, clock, registry };
}

describe("the tester build's share links (R1, R4, R5)", () => {
  it("none, then one; changing keeps the token and the end", async () => {
    const { feed, clock } = tester();
    expect((await feed.share(ALBUM)).active).toBe(false);
    const made = await feed.setShare(ALBUM, { best: 10, expires_in_days: 7, people: false, hidden: [] });
    expect(made.token).toMatch(/^[A-Za-z0-9_-]{32}$/);
    clock.t += 86_400_000;
    const changed = await feed.setShare(ALBUM, { best: 10, people: true, hidden: ["p2", "nope"] });
    expect([changed.token, changed.expires_at, changed.hidden]).toEqual([made.token, made.expires_at, ["p2"]]);
  });

  it("refuses sizes and expiries the service does not offer, and unknown albums", async () => {
    const { feed } = tester();
    await expect(feed.setShare(ALBUM, { best: 7, people: false, hidden: [] })).rejects.toMatchObject({ status: 422 });
    await expect(feed.setShare(ALBUM, { best: 10, expires_in_days: 5, people: false, hidden: [] })).rejects.toBeInstanceOf(ApiError);
    await expect(feed.share("run-nope")).rejects.toMatchObject({ status: 404 });
  });

  it("shows the Best N picks minus hidden, renumbered, and no people unless named", async () => {
    const { feed, viewer } = tester();
    const { token } = await feed.setShare(ALBUM, { best: 10, people: true, hidden: ["p2"] });
    const album = (await viewer.album(token!))!;
    expect(album.name).toBe("Alpha Trip");
    expect(album.photos.map((p) => [p.n, p.reason])).toEqual([[1, "Best of this moment"], [2, "2nd best of this moment"]]);
    // image addresses hold storage keys (spec-123 risk C5); everything else names no photo and no album
    const noLinks = album.photos.map((p) => ({ n: p.n, reason: p.reason, scene: p.scene, taken_at: p.taken_at }));
    expect(JSON.stringify({ ...album, photos: noLinks })).not.toMatch(/p1|p2|p3|run-alpha|photo_id/);
    expect(album.people).toEqual([]);
    await feed.renamePerson(ALBUM, "person_2", "Maya");
    expect((await viewer.album(token!))!.people.map((p) => p.name)).toEqual(["Maya"]);
    expect(await viewer.saveLink(token!, 1)).toContain("download=20250822_195716.jpg");
    expect(await viewer.saveLink(token!, 3)).toBeNull();
  });

  it("ends when turned off, when it expires, and with its album (a restore does not bring it back)", async () => {
    const { feed, viewer, clock } = tester();
    let { token } = await feed.setShare(ALBUM, { best: 10, people: false, hidden: [] });
    await feed.stopSharing(ALBUM);
    expect(await viewer.album(token!)).toBeNull();
    ({ token } = await feed.setShare(ALBUM, { best: 10, expires_in_days: 7, people: false, hidden: [] }));
    clock.t += 7 * 86_400_000;
    expect(await viewer.album(token!)).toBeNull();
    ({ token } = await feed.setShare(ALBUM, { best: 10, expires_in_days: null, people: false, hidden: [] }));
    await feed.deleteAlbum(ALBUM);
    await feed.restoreAlbum(ALBUM);
    expect(await viewer.album(token!)).toBeNull();
    expect((await feed.share(ALBUM)).active).toBe(false);
  });

  it("Start over forgets every link", async () => {
    const { feed, viewer } = tester();
    const { token } = await feed.setShare(ALBUM, { best: 10, people: false, hidden: [] });
    feed.reset();
    expect(await viewer.album(token!)).toBeNull();
  });

  it("a registry drops a link by album and answers null after its end", () => {
    const r = new ShareRegistry();
    r.put({ token: "t", albumId: "a", trip: "x", best: 10, hidden: [], people: false, createdAt: "", expiresAt: "2027-01-01T00:00:00Z" });
    expect(r.get("t", Date.parse("2026-12-31T00:00:00Z"))?.albumId).toBe("a");
    expect(r.get("t", Date.parse("2027-01-01T00:00:00Z"))).toBeNull();
    r.drop("a");
    expect(r.byAlbum("a")).toBeNull();
  });
});
