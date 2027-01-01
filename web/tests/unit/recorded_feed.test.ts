// ut_RecordedFeed: the recorded feed answers the AlbumFeed interface from recorded bodies (spec-122 T1.7).
// The fixture is a tiny made-up recording (JSON only, no photos), so this runs in CI.
import path from "node:path";

import { describe, expect, it } from "vitest";

import { ApiError } from "@/lib/errors";
import { RecordedFeed } from "@/lib/recorded";
import { LocalSigner, R2Signer, signerFromEnv } from "@/lib/signer";

const ROOT = path.join(__dirname, "fixtures", "recorded");
const feed = () => new RecordedFeed(ROOT, new LocalSigner());

describe("RecordedFeed", () => {
  it("lists only the trips whose folder is there (a trip still being recorded is skipped)", async () => {
    const albums = await feed().albums();
    expect(albums.map((a) => a.job_id)).toEqual(["run-alpha"]);
  });

  it("finds a trip folder through checks.json run ids", async () => {
    expect([...(await feed().trips()).entries()]).toEqual([["run-alpha", "alpha"]]);
  });

  it("answers the account from api/me.json", async () => {
    expect((await feed().me()).usage?.albums_limit).toBe(3);
  });

  it("serves the Best N body with links resolved against the trip folder", async () => {
    const page = await feed().photos("run-alpha", 10);
    expect(page.photos).toHaveLength(3);
    expect(page.photos[0].display_url).toBe("/tester-img/alpha/img/display/p1.jpg");
    expect(page.photos[0].view_url).toBe("/tester-img/alpha/img/view/p1.jpg");
    expect(page.photos[1].view_url).toBeNull();
    expect(page.short).toBe(true);
  });

  it("serves best=all from photos_all.json, with the photos not picked", async () => {
    const page = await feed().photos("run-alpha", "all");
    expect(page.photos.filter((p) => !p.picked).map((p) => p.photo_id)).toEqual(["p4"]);
  });

  it("answers a 404 ApiError for an album it does not have", async () => {
    await expect(feed().album("run-missing")).rejects.toMatchObject({ status: 404, code: "not_found" });
    await expect(feed().photos("nope", 10)).rejects.toBeInstanceOf(ApiError);
  });

  it("lists people with face pictures and keeps a rename in memory", async () => {
    const f = feed();
    const people = await f.people("run-alpha");
    expect(people[0].crop_url).toBe("/tester-img/alpha/img/faces/278.jpg");
    expect(people[1].crop_url).toBeNull();
    const after = await f.renamePerson("run-alpha", "person_2", "  Anna   Maria ");
    expect(after[0].name).toBe("Anna Maria");
    expect((await f.people("run-alpha"))[0].name).toBe("Anna Maria");
  });

  it("refuses an empty or too long name and an unknown person", async () => {
    const f = feed();
    await expect(f.renamePerson("run-alpha", "person_2", "   ")).rejects.toMatchObject({ code: "bad_name" });
    await expect(f.renamePerson("run-alpha", "person_2", "x".repeat(61))).rejects.toMatchObject({ code: "bad_name" });
    await expect(f.renamePerson("run-alpha", "person_9", "Anna")).rejects.toMatchObject({ status: 404 });
  });

  it("makes a download link for Save photo from the view copy, falling back to the grid copy", async () => {
    const f = feed();
    expect(await f.saveLink("run-alpha", "p1")).toBe("/tester-img/alpha/img/view/p1.jpg?download=p1.jpg");
    expect(await f.saveLink("run-alpha", "p2")).toBe("/tester-img/alpha/img/display/p2.jpg?download=p2.jpg");
    await expect(f.saveLink("run-alpha", "p9")).rejects.toMatchObject({ status: 404 });
  });
});

describe("LinkSigner", () => {
  const settings = {
    accountId: "acct123",
    accessKeyId: "AKIDEXAMPLE",
    secretAccessKey: "secret-example",
    bucket: "bucket",
    prefix: "tester/recorded/",
    expiresSeconds: 900,
  };

  it("R2Signer makes a short-lived signed link under the tester prefix", async () => {
    const url = new URL(await new R2Signer(settings).sign("alpha/img/view/p1.jpg"));
    expect(url.host).toBe("acct123.r2.cloudflarestorage.com");
    expect(url.pathname).toBe("/bucket/tester/recorded/alpha/img/view/p1.jpg");
    expect(url.searchParams.get("X-Amz-Expires")).toBe("900");
    expect(url.searchParams.get("X-Amz-Signature")).toMatch(/^[0-9a-f]{64}$/);
    expect(url.toString()).not.toContain("secret-example");
  });

  it("R2Signer asks storage to send a download as a file", async () => {
    const url = new URL(await new R2Signer(settings).sign("alpha/img/view/p1.jpg", "p1.jpg"));
    expect(url.searchParams.get("response-content-disposition")).toBe('attachment; filename="p1.jpg"');
  });

  it("signerFromEnv: local by default; r2 needs every R2 variable", () => {
    expect(signerFromEnv({})).toBeInstanceOf(LocalSigner);
    expect(() => signerFromEnv({ ALBUMIFY_IMAGES: "r2", R2_BUCKET: "b" })).toThrow(/R2_ACCOUNT_ID/);
    const env = { ALBUMIFY_IMAGES: "r2", R2_ACCOUNT_ID: "a", R2_ACCESS_KEY_ID: "k", R2_SECRET_ACCESS_KEY: "s", R2_BUCKET: "b" };
    expect(signerFromEnv(env)).toBeInstanceOf(R2Signer);
  });
});
