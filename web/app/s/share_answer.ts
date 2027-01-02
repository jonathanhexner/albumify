/** The viewer's two server routes answer the same way (spec-123 R7): JSON, never cached, never indexed, no
 * referrer; an ended link is one answer (404 link_off) whatever the reason. Sealed: imports no feed or client. */
import { NextResponse } from "next/server";

import { SharedBusy, wellFormed } from "@/lib/shared";

export const SHARE_HEADERS = {
  "Cache-Control": "no-store",
  "X-Robots-Tag": "noindex, nofollow",
  "Referrer-Policy": "no-referrer",
} as const;

export function answer(body: unknown, status = 200): NextResponse {
  return NextResponse.json(body, { status, headers: SHARE_HEADERS });
}

/** The token from the posted body, or null when there is none that could be one. */
export async function tokenOf(request: Request): Promise<{ token: string; n: number } | null> {
  const body = (await request.json().catch(() => null)) as { token?: unknown; n?: unknown } | null;
  const token = typeof body?.token === "string" ? body.token : "";
  return wellFormed(token) ? { token, n: Number(body?.n ?? 0) } : null;
}

/** The viewer's address as the platform saw it (first `x-forwarded-for` hop), for the service's miss limit
 * (spec-128 R9); undefined when there is none. */
export function viewerOf(request: Request): string | undefined {
  const first = (request.headers.get("x-forwarded-for") ?? "").split(",")[0].trim();
  return first && first.length <= 64 ? first : undefined;
}

/** Run one share read: null -> 404 link_off, busy -> 429; the token never reaches a log. */
export async function shareRead<T>(kind: string, read: () => Promise<T | null>): Promise<NextResponse> {
  try {
    const value = await read();
    return value === null ? answer({ code: "link_off" }, 404) : answer(value);
  } catch (error) {
    if (error instanceof SharedBusy) return answer({ code: "too_many_requests" }, 429);
    console.error(`share ${kind} failed`, { error: String(error) });
    return answer({ code: "service_down" }, 502);
  }
}
