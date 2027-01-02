/** The feed the server pages use, picked once per server process by `ALBUMIFY_FEED` (spec-122 T1.7):
 * `recorded` -> `RecordedFeed` over `ALBUMIFY_RECORDED_DIR` (default web/.tester-data, written at deploy time),
 * a tester upload taking `ALBUMIFY_SIM_SECONDS` (default 45);
 * anything else -> the live `ApiClient` at `ALBUMIFY_API_URL` with the signed-in user's Clerk token. */
import path from "node:path";

import { ApiClient } from "@/lib/api";
import { feedKind, type Feed } from "@/lib/feed";
import { RecordedFeed } from "@/lib/recorded";
import { signerFromEnv } from "@/lib/signer";

// One feed per server process. Next bundles pages, route handlers and server actions in separate module layers, so
// a module-level variable would exist once per layer: the recorded feed's memory (made albums, deletes, renames)
// would differ between the state route and the pages. globalThis is shared by all of them.
const slot = globalThis as typeof globalThis & { __albumifyFeed?: Feed };

export function serverFeed(env: Record<string, string | undefined> = process.env): Feed {
  slot.__albumifyFeed ??= feedKind(env) === "recorded" ? recordedFeed(env) : liveFeed(env);
  return slot.__albumifyFeed;
}

function recordedFeed(env: Record<string, string | undefined>): Feed {
  const root = env.ALBUMIFY_RECORDED_DIR || path.join(process.cwd(), ".tester-data");
  const simSeconds = Number(env.ALBUMIFY_SIM_SECONDS) || undefined;   // a tester upload's length (e2e: short)
  console.info("feed: recorded", { root, images: env.ALBUMIFY_IMAGES ?? "local", simSeconds: simSeconds ?? "default" });
  return new RecordedFeed(root, signerFromEnv(env), { simSeconds });
}

function liveFeed(env: Record<string, string | undefined>): Feed {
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
