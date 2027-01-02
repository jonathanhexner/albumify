// ut_RecordedActions: what the tester build keeps in memory (spec-122 R4, R6, R11): an upload played through from
// queued to done into an album that appears in the list, this month's usage going up, and the delete / restore
// story with the album service's rules (busy while being made, restorable 30 days, delete for good).
import path from "node:path";

import { describe, expect, it } from "vitest";

import { RecordedFeed, LIMITS } from "@/lib/recorded";
import { LocalSigner } from "@/lib/signer";
import { stateAt } from "@/lib/simulator";

const ROOT = path.join(__dirname, "fixtures", "recorded");
const DAY = 24 * 60 * 60 * 1000;

function world() {
  const clock = { t: Date.parse("2027-01-02T10:00:00Z") };
  const feed = new RecordedFeed(ROOT, new LocalSigner(), { simSeconds: 100, now: () => clock.t });
  return { feed, clock };
}

const files = [
  { name: "a.jpg", size: 2_000_000, content_type: "image/jpeg" },
  { name: "b.HEIC", size: 3_000_000, content_type: null },
];

async function made(feed: RecordedFeed) {
  const ticket = await feed.createUpload(files, "Rome");
  const { job_id } = await feed.completeUpload(ticket.upload_id);
  return { ticket, id: job_id };
}

describe("RecordedFeed: a tester upload", () => {
  it("gives one link per file with the service's content type, then new links for the missing ones", async () => {
    const { feed } = world();
    const ticket = await feed.createUpload(files, " Rome ");
    expect(ticket.files.map((f) => f.content_type)).toEqual(["image/jpeg", "image/heic"]);
    expect(ticket.files[1].url).toMatch(/^simulated:/);
    expect(ticket.n_photos).toBe(2);
    const again = await feed.resign(ticket.upload_id, [1]);
    expect(again.files.map((f) => [f.index, f.name])).toEqual([[1, "b.HEIC"]]);
  });

  it("walks queued -> staging -> running -> loading -> done, then shows the sample trip", async () => {
    const { feed, clock } = world();
    const start = clock.t;
    const { id } = await made(feed);
    const seen: string[] = [];
    for (const second of [0, 20, 50, 90, 100]) {
      clock.t = start + second * 1000;
      seen.push((await feed.album(id)).state);
    }
    expect(seen).toEqual(["queued", "staging", "running", "loading", "done"]);
    const album = await feed.album(id);
    expect(album.name).toBe("Rome");
    expect(album.n_photos).toBe(4);                       // the sample's photos once done
    expect((await feed.photos(id, 10)).photos.length).toBeGreaterThan(0);
  });

  it("refuses the photos of an album still being made (409 not_ready)", async () => {
    const { feed } = world();
    const { id } = await made(feed);
    await expect(feed.photos(id, 10)).rejects.toMatchObject({ status: 409, code: "not_ready" });
    expect((await feed.album(id)).n_photos).toBe(2);       // the count that was sent, while it is being made
  });

  it("lists the made album first and counts it in this month's usage", async () => {
    const { feed } = world();
    const before = (await feed.me()).usage!;
    const { id } = await made(feed);
    expect((await feed.albums())[0].job_id).toBe(id);
    const after = (await feed.me()).usage!;
    expect([after.albums_used - before.albums_used, after.photos_used - before.photos_used]).toEqual([1, 2]);
    expect((await feed.me()).limits).toEqual(LIMITS);
  });

  it("stateAt follows the fixed shares of the run", () => {
    expect([0, 0.09, 0.1, 0.5, 0.9, 0.96, 3].map(stateAt)).toEqual(["queued", "queued", "staging", "running", "loading", "done", "done"]);
  });
});

describe("RecordedFeed: delete and restore", () => {
  it("hides a deleted album everywhere but the Deleted list, restorable until 30 days later", async () => {
    const { feed } = world();
    await feed.deleteAlbum("run-alpha");
    expect((await feed.albums()).map((a) => a.job_id)).toEqual([]);
    await expect(feed.album("run-alpha")).rejects.toMatchObject({ status: 404 });
    await expect(feed.photos("run-alpha", 10)).rejects.toMatchObject({ status: 404 });
    const [deleted] = await feed.deletedAlbums();
    expect(deleted.job_id).toBe("run-alpha");
    expect(Date.parse(deleted.restore_until!) - Date.parse(deleted.deleted_at!)).toBe(LIMITS.restore_days * DAY);
    expect((await feed.restoreAlbum("run-alpha")).job_id).toBe("run-alpha");
    expect(await feed.deletedAlbums()).toEqual([]);
  });

  it("can't restore after the 30 days (410 too_late), and the album leaves the Deleted list", async () => {
    const { feed, clock } = world();
    await feed.deleteAlbum("run-alpha");
    clock.t += (LIMITS.restore_days + 1) * DAY;
    expect(await feed.deletedAlbums()).toEqual([]);
    await expect(feed.restoreAlbum("run-alpha")).rejects.toMatchObject({ status: 410, code: "too_late" });
  });

  it("won't delete an album still being made (409 busy)", async () => {
    const { feed } = world();
    const { id } = await made(feed);
    await expect(feed.deleteAlbum(id)).rejects.toMatchObject({ status: 409, code: "busy" });
    await expect(feed.deleteForGood(id)).rejects.toMatchObject({ status: 409, code: "busy" });
  });

  it("delete for good: from the album or from the Deleted list; gone, and no restore", async () => {
    const { feed } = world();
    await feed.deleteAlbum("run-alpha");
    await feed.deleteForGood("run-alpha");
    expect(await feed.deletedAlbums()).toEqual([]);
    await expect(feed.restoreAlbum("run-alpha")).rejects.toMatchObject({ status: 404 });
    await expect(feed.deleteForGood("run-alpha")).rejects.toMatchObject({ status: 404 });
  });

  it("tester Start over forgets made albums, deletes and usage", async () => {
    const { feed } = world();
    await made(feed);
    await feed.deleteAlbum("run-alpha");
    feed.reset();
    expect((await feed.albums()).map((a) => a.job_id)).toEqual(["run-alpha"]);
    expect(await feed.deletedAlbums()).toEqual([]);
    expect((await feed.me()).usage!.albums_used).toBe(0);
  });

  it("a deleted made album still counts this month", async () => {
    const { feed, clock } = world();
    const { id } = await made(feed);
    clock.t += 200_000;
    await feed.deleteAlbum(id);
    expect((await feed.me()).usage!.albums_used).toBe(1);
  });
});
