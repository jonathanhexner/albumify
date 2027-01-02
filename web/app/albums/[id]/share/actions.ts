"use server";
/** The owner's share link (spec-123 R10): make or change it, turn it off. The answer is the site's words, never the
 * service's; the token is never logged. */
import { revalidatePath } from "next/cache";

import { forError } from "@/lib/copy";
import { serverFeed } from "@/lib/server_feed";
import type { ShareLink, ShareSettings } from "@/lib/types";

export interface ShareResult {
  ok: boolean;
  link?: ShareLink;
  error?: string;
}

export async function saveShare(albumId: string, settings: ShareSettings): Promise<ShareResult> {
  try {
    const link = await serverFeed().setShare(albumId, settings);
    console.info("share link set", { albumId, best: link.best, hidden: link.hidden.length, people: link.people });
    revalidatePath(`/albums/${albumId}/share`);
    return { ok: true, link };
  } catch (error) {
    console.error("share link not set", { albumId, error: String(error) });
    return { ok: false, error: forError(error) };
  }
}

export async function stopShare(albumId: string): Promise<ShareResult> {
  try {
    await serverFeed().stopSharing(albumId);
    console.info("share link turned off", { albumId });
    revalidatePath(`/albums/${albumId}/share`);
    return { ok: true };
  } catch (error) {
    console.error("share link not turned off", { albumId, error: String(error) });
    return { ok: false, error: forError(error) };
  }
}
