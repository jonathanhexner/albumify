// ut_ApiClient: the live album-service client (spec-122 R1, T1.3): a fresh token per request, one retry after a
// 401, errors carry status + machine code; and the feed switch (ALBUMIFY_FEED).
import { describe, expect, it, vi } from "vitest";

import { ApiClient, type Fetch } from "@/lib/api";
import { ApiError, codeForStatus } from "@/lib/errors";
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
