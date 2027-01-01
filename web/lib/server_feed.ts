/** The feed the server pages use, picked once per server process by `ALBUMIFY_FEED` (spec-122 T1.7):
 * `recorded` -> `RecordedFeed` over `ALBUMIFY_RECORDED_DIR` (default web/.tester-data, written at deploy time);
 * anything else -> the live `ApiClient` at `ALBUMIFY_API_URL` with the signed-in user's Clerk token. */
import path from "node:path";

import { ApiClient } from "@/lib/api";
import { feedKind, type AlbumFeed } from "@/lib/feed";
import { RecordedFeed } from "@/lib/recorded";
import { signerFromEnv } from "@/lib/signer";

let shared: AlbumFeed | null = null;

export function serverFeed(env: Record<string, string | undefined> = process.env): AlbumFeed {
  shared ??= feedKind(env) === "recorded" ? recordedFeed(env) : liveFeed(env);
  return shared;
}

function recordedFeed(env: Record<string, string | undefined>): AlbumFeed {
  const root = env.ALBUMIFY_RECORDED_DIR || path.join(process.cwd(), ".tester-data");
  console.info("feed: recorded", { root, images: env.ALBUMIFY_IMAGES ?? "local" });
  return new RecordedFeed(root, signerFromEnv(env));
}

function liveFeed(env: Record<string, string | undefined>): AlbumFeed {
  const base = env.ALBUMIFY_API_URL;
  if (!base) throw new Error("ALBUMIFY_API_URL is not set (or set ALBUMIFY_FEED=recorded)");
  const template = env.ALBUMIFY_CLERK_TEMPLATE || undefined;   // the template that adds the email (T1.2)
  // on the server every call asks Clerk for the session's token again, so the retry after a 401 gets a new one
  return new ApiClient(base.replace(/\/$/, ""), async () => {
    const { auth } = await import("@clerk/nextjs/server");
    const session = await auth();
    return session.getToken(template ? { template } : undefined);
  });
}
