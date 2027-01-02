"use server";
/** Withdraw face grouping from Account (spec-122 R3): DELETE /v1/me/consent. What withdrawing does to albums
 * already made is an owner decision still open (REVIEW.md F12); today the service keeps their people groups, and
 * the words on the Account page say only that. */
import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";

import { serverFeed } from "@/lib/server_feed";

export async function withdrawFaces(): Promise<void> {
  let ok = true;
  try {
    await serverFeed().withdrawFaces();
    console.info("face grouping withdrawn");
  } catch (error) {
    console.error("withdraw face grouping failed", { error: String(error) });
    ok = false;
  }
  revalidatePath("/", "layout");
  redirect(ok ? "/account?withdrawn=1" : "/account?failed=1");
}
