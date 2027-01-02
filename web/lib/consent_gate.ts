/** Server pages that make or show albums open only after the consent screen (spec-122 R3): an account without
 * face grouping and the beta terms is sent to /welcome, then back. The album service enforces the same rule. */
import { redirect } from "next/navigation";

import { needsConsent } from "@/lib/consent";
import { serverFeed } from "@/lib/server_feed";
import type { Me } from "@/lib/types";

export async function requireConsent(back: string): Promise<Me> {
  const me = await serverFeed().me();
  if (needsConsent(me)) redirect(`/welcome?next=${encodeURIComponent(back)}`);
  return me;
}
