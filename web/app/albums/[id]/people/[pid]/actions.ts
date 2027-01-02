"use server";
/** Rename a person (spec-122 R10). The feed checks the name; the answer is the site's words, never the service's. */
import { revalidatePath } from "next/cache";

import { forError } from "@/lib/copy";
import { serverFeed } from "@/lib/server_feed";

export interface RenameResult {
  ok: boolean;
  name?: string;
  error?: string;
}

export async function renamePerson(albumId: string, personId: string, name: string): Promise<RenameResult> {
  try {
    const people = await serverFeed().renamePerson(albumId, personId, name);
    console.info("rename person", { albumId, personId });
    revalidatePath(`/albums/${albumId}`, "layout");
    return { ok: true, name: people.find((p) => p.person_id === personId)?.name ?? name };
  } catch (error) {
    console.error("rename person failed", { albumId, personId, error: String(error) });
    return { ok: false, error: forError(error) };
  }
}
