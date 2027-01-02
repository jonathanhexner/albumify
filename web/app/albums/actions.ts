"use server";
/** The one delete story (spec-122 R11): delete hides the album and keeps it restorable; restore brings it back;
 * delete for good needs the album's name typed (case ignored), checked here again. */
import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";

import { forError, t } from "@/lib/copy";
import { nameMatches } from "@/lib/shelf";
import { serverFeed } from "@/lib/server_feed";

export interface ActionResult {
  ok: boolean;
  error?: string;
}

async function act(what: string, albumId: string, run: () => Promise<unknown>): Promise<ActionResult> {
  console.info(`${what} start`, { albumId });
  try {
    await run();
  } catch (error) {
    console.error(`${what} failed`, { albumId, error: String(error) });
    return { ok: false, error: forError(error) };
  }
  console.info(`${what} done`, { albumId });
  revalidatePath("/albums", "layout");
  return { ok: true };
}

export async function deleteAlbum(albumId: string): Promise<ActionResult> {
  const result = await act("album delete", albumId, () => serverFeed().deleteAlbum(albumId));
  if (result.ok) redirect(`/albums?deleted=${encodeURIComponent(albumId)}`);
  return result;
}

export async function restoreAlbum(albumId: string): Promise<ActionResult> {
  return act("album restore", albumId, () => serverFeed().restoreAlbum(albumId));
}

/** The name the user sees for the album, shown or deleted (the confirm compares against this, not the client's). */
async function shownName(albumId: string): Promise<string | null> {
  const feed = serverFeed();
  const album = (await feed.album(albumId).catch(() => null)) ?? (await feed.deletedAlbums()).find((a) => a.job_id === albumId);
  return album ? album.name ?? t("albums.untitled") : null;
}

export async function deleteForGood(albumId: string, typed: string): Promise<ActionResult> {
  const name = await shownName(albumId);
  if (name === null) return { ok: false, error: t("errors.not_found") };
  if (!nameMatches(typed, name)) return { ok: false, error: t("errors.name_mismatch") };
  const result = await act("album delete for good", albumId, () => serverFeed().deleteForGood(albumId));
  if (result.ok) redirect(`/albums?gone=${encodeURIComponent(name)}`);
  return result;
}
