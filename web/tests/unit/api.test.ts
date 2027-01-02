// ut_ApiClient: the live album-service client (spec-122 R1, T1.3): a fresh token per request, one retry after a
// 401, errors carry status + machine code; and the feed switch (ALBUMIFY_FEED).
import { describe, expect, it, vi } from "vitest";

import { ApiClient, type Fetch } from "@/lib/api";
import { ApiError, codeForStatus, toApiError } from "@/lib/errors";
import { feedKind } from "@/lib/feed";
import { contentPolicy, securityHeaders } from "@/lib/headers";

function reply(status: number, body: unknown = {}): Response {
  return new Response(status === 204 ? null : JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}

function client(responses: Response[], tokens = ["t1", "t2", "t3"]) {
  const calls: { url: string; init: RequestInit }[] = [];
  const fetcher = vi.fn(async (url: string | URL | Request, init?: RequestInit) => {
    calls.push({ url: String(url), init: init ?? {} });
    return responses.shift() ?? reply(500);
  }) as unknown as Fetch;
  const freshFlags: boolean[] = [];
  const token = vi.fn(async (fresh: boolean) => {
    freshFlags.push(fresh);
    return tokens.shift() ?? null;
  });
  return { api: new ApiClient("https://api.test", token, fetcher), calls, freshFlags, token };
}

const header = (init: RequestInit, name: string) => (init.headers as Record<string, string>)[name];

describe("ApiClient", () => {
  it("asks for a token on every request and sends it as a bearer", async () => {
    const { api, calls, token } = client([reply(200, []), reply(200, [])]);
    await api.albums();
    await api.albums();
    expect(token).toHaveBeenCalledTimes(2);
    expect(header(calls[0].init, "Authorization")).toBe("Bearer t1");
    expect(header(calls[1].init, "Authorization")).toBe("Bearer t2");
    expect(calls[0].url).toBe("https://api.test/v1/albums");
  });

  it("retries once with a fresh token after a 401", async () => {
    const { api, calls, freshFlags } = client([reply(401), reply(200, { id: "u" })]);
    expect((await api.me()).id).toBe("u");
    expect(calls).toHaveLength(2);
    expect(freshFlags).toEqual([false, true]);
    expect(header(calls[1].init, "Authorization")).toBe("Bearer t2");
  });

  it("gives up after the second 401 with sign_in_again", async () => {
    const { api, calls } = client([reply(401), reply(401)]);
    await expect(api.me()).rejects.toMatchObject({ status: 401, code: "sign_in_again" });
    expect(calls).toHaveLength(2);
  });

  it("takes the machine code from the body when the service sends one", async () => {
    const { api } = client([reply(429, { detail: "internal words", code: "monthly_limit" })]);
    const err = await api.album("a").catch((e: unknown) => e);
    expect(err).toBeInstanceOf(ApiError);
    expect((err as ApiError).code).toBe("monthly_limit");
    expect((err as ApiError).message).not.toContain("internal words");
  });

  it("encodes ids and Best sizes into the path", async () => {
    const { api, calls } = client([reply(200, { photos: [] }), reply(200, [])]);
    await api.photos("a/b", "all");
    await api.people("x y");
    expect(calls[0].url).toBe("https://api.test/v1/albums/a%2Fb/photos?best=all");
    expect(calls[1].url).toBe("https://api.test/v1/albums/x%20y/people");
  });

  it("renames with PATCH and a JSON body", async () => {
    const { api, calls } = client([reply(200, [])]);
    await api.renamePerson("a", "person_1", "Anna");
    expect(calls[0].init.method).toBe("PATCH");
    expect(calls[0].init.body).toBe(JSON.stringify({ name: "Anna" }));
    expect(header(calls[0].init, "Content-Type")).toBe("application/json");
  });

  it("reads the save link's url", async () => {
    const { api, calls } = client([reply(200, { url: "https://r2.example/p.jpg" })]);
    expect(await api.saveLink("a", "p1")).toBe("https://r2.example/p.jpg");
    expect(calls[0].url).toBe("https://api.test/v1/albums/a/photos/p1/save");
  });

  it("sends no Authorization header when there is no session", async () => {
    const { api, calls } = client([reply(200, [])], []);
    await api.albums();
    expect(header(calls[0].init, "Authorization")).toBeUndefined();
  });
});

describe("ApiClient: uploads and the delete story (R4, R11)", () => {
  it("creates an upload with the files and the trip name, then completes it", async () => {
    const { api, calls } = client([reply(201, { upload_id: "up-1", files: [] }), reply(200, { job_id: "j", status: "queued" })]);
    await api.createUpload([{ name: "a.jpg", size: 3, content_type: "image/jpeg" }], "Rome");
    expect((await api.completeUpload("up-1")).job_id).toBe("j");
    expect(calls[0].url).toBe("https://api.test/v1/uploads");
    expect(JSON.parse(String(calls[0].init.body))).toEqual({ files: [{ name: "a.jpg", size: 3, content_type: "image/jpeg" }], name: "Rome" });
    expect(calls[1].url).toBe("https://api.test/v1/uploads/up-1/complete");
    expect(calls[1].init.method).toBe("POST");
  });

  it("asks for new links for the missing files by index", async () => {
    const { api, calls } = client([reply(200, { expires_at: "x", files: [] })]);
    await api.resign("up-1", [2, 5]);
    expect(calls[0].url).toBe("https://api.test/v1/uploads/up-1/resign");
    expect(JSON.parse(String(calls[0].init.body))).toEqual({ missing: [2, 5] });
  });

  it("reads the limits from the account, and says so when the service has none yet", async () => {
    const limits = { max_photos: 1000 };
    const { api } = client([reply(200, { id: "u", limits }), reply(200, { id: "u" })]);
    expect(await api.limits()).toEqual(limits);
    await expect(api.limits()).rejects.toMatchObject({ status: 501, code: "limits_unavailable" });
  });

  it("lists deleted albums, deletes (204), restores", async () => {
    const { api, calls } = client([reply(200, []), reply(204), reply(200, { job_id: "a" })]);
    await api.deletedAlbums();
    await expect(api.deleteAlbum("a")).resolves.toBeUndefined();
    expect((await api.restoreAlbum("a")).job_id).toBe("a");
    expect(calls.map((c) => `${c.init.method} ${c.url}`)).toEqual([
      "GET https://api.test/v1/albums?deleted=true",
      "DELETE https://api.test/v1/albums/a",
      "POST https://api.test/v1/albums/a/restore",
    ]);
  });

  it("takes today's wording key from detail.status (deleting an album still being made)", async () => {
    const { api } = client([reply(409, { detail: { message: "internal", status: "busy" } })]);
    await expect(api.deleteAlbum("a")).rejects.toMatchObject({ status: 409, code: "busy" });
  });

  it("carries the reset date of a monthly limit; a 503 with a date is the spend cap", () => {
    expect(toApiError(429, { detail: { message: "m", resets_on: "2027-02-01" } })).toMatchObject({ code: "monthly_limit", resetsOn: "2027-02-01" });
    expect(toApiError(503, { detail: { message: "m", resets_on: "2027-02-01" } }).code).toBe("spend_cap");
    expect(toApiError(503, {}).code).toBe("service_down");
    expect(toApiError(415, { detail: "a.gif: only JPEG photos" }).code).toBe("bad_type");
  });
});

describe("codes, feed switch and headers", () => {
  it("maps statuses to machine codes", () => {
    expect(codeForStatus(404)).toBe("not_found");
    expect(codeForStatus(503)).toBe("service_down");
    expect(codeForStatus(418)).toBe("unknown");
  });

  it("picks the recorded feed only when asked", () => {
    expect(feedKind({ ALBUMIFY_FEED: "recorded" })).toBe("recorded");
    expect(feedKind({})).toBe("live");
    expect(feedKind({ ALBUMIFY_FEED: "Recorded " })).toBe("live");
  });

  it("security headers: no referrer, no framing, photos only from self or R2", () => {
    const byKey = Object.fromEntries(securityHeaders(false).map((h) => [h.key, h.value]));
    expect(byKey["Referrer-Policy"]).toBe("no-referrer");
    expect(byKey["X-Frame-Options"]).toBe("DENY");
    expect(contentPolicy(false)).toContain("frame-ancestors 'none'");
    expect(contentPolicy(false)).toContain("img-src 'self' blob: https://*.r2.cloudflarestorage.com");
    expect(contentPolicy(false)).not.toContain("unsafe-eval");
    expect(contentPolicy(true)).toContain("unsafe-eval");
  });
});
