"use server";
/** First-visit consent (spec-122 R3): both boxes ticked -> POST /v1/me/consent records face grouping and the beta
 * terms with their dates; then on to where the visitor was going. Checked here again, not only in the browser. */
import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";

import { agreedToBoth, nextPath } from "@/lib/consent";
import { serverFeed } from "@/lib/server_feed";

export async function agree(form: FormData): Promise<void> {
  const next = nextPath(form.get("next"));
  if (!agreedToBoth(form)) redirect(`/welcome?missing=1&next=${encodeURIComponent(next)}`);
  let ok = true;
  try {
    await serverFeed().agree();
    console.info("consent recorded");
  } catch (error) {
    console.error("consent failed", { error: String(error) });
    ok = false;
  }
  if (!ok) redirect(`/welcome?failed=1&next=${encodeURIComponent(next)}`);
  revalidatePath("/", "layout");
  redirect(next);
}
