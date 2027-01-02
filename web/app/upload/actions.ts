"use server";
/** The upload's album-service calls, made on the server with the signed-in user's token (spec-122 R4). The photos
 * themselves go from the browser straight to storage on the signed links; only these small calls pass here.
 * Answers carry the site's words on failure, never the service's. */
import { forError } from "@/lib/copy";
import { serverFeed } from "@/lib/server_feed";
import type { FileSpec, Resigned, UploadComplete, UploadTicket } from "@/lib/types";
import type { Answer } from "@/lib/upload_run";

async function answer<T>(what: string, ids: Record<string, unknown>, run: () => Promise<T>): Promise<Answer<T>> {
  console.info(`${what} start`, ids);
  try {
    const value = await run();
    console.info(`${what} done`, ids);
    return { ok: true, value };
  } catch (error) {
    console.error(`${what} failed`, { ...ids, error: String(error) });
    return { ok: false, error: forError(error) };
  }
}

export async function startUpload(files: FileSpec[], name: string | null): Promise<Answer<UploadTicket>> {
  return answer("upload create", { files: files.length }, () => serverFeed().createUpload(files, name));
}

export async function resignUpload(uploadId: string, missing: number[]): Promise<Answer<Resigned>> {
  return answer("upload resign", { uploadId, missing: missing.length }, () => serverFeed().resign(uploadId, missing));
}

export async function finishUpload(uploadId: string, name: string | null): Promise<Answer<UploadComplete>> {
  return answer("upload complete", { uploadId }, () => serverFeed().completeUpload(uploadId, name));
}
