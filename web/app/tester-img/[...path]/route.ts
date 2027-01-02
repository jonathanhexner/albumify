/** Recorded images from this PC's recorded folder, for development and the e2e tests only
 * (`ALBUMIFY_FEED=recorded` and `ALBUMIFY_IMAGES=local`); the tester app on Vercel uses signed R2 links and this
 * route answers 404 there. Only `<trip>/img/{display,view,faces}/<name>.jpg` is served. */
import { readFile } from "node:fs/promises";
import path from "node:path";

import { NextResponse } from "next/server";

import { feedKind } from "@/lib/feed";

export const dynamic = "force-dynamic";

const SAFE = /^[a-z0-9_-]+\/img\/(display|view|faces)\/[A-Za-z0-9_.-]+\.jpg$/;
const DOWNLOAD = /^[A-Za-z0-9_.-]+\.jpg$/;

function localImagesOn(env: Record<string, string | undefined> = process.env): boolean {
  return feedKind(env) === "recorded" && (env.ALBUMIFY_IMAGES ?? "local") === "local" && Boolean(env.ALBUMIFY_RECORDED_DIR);
}

export async function GET(request: Request, { params }: { params: Promise<{ path: string[] }> }) {
  const rel = (await params).path.join("/");
  if (!localImagesOn() || !SAFE.test(rel) || rel.includes("..")) return new NextResponse(null, { status: 404 });
  const file = path.join(process.env.ALBUMIFY_RECORDED_DIR!, rel);
  const bytes = await readFile(file).catch(() => null);
  if (!bytes) return new NextResponse(null, { status: 404 });
  const headers: Record<string, string> = { "Content-Type": "image/jpeg", "Cache-Control": "private, max-age=3600" };
  const download = new URL(request.url).searchParams.get("download");
  if (download && DOWNLOAD.test(download)) headers["Content-Disposition"] = `attachment; filename="${download}"`;
  return new NextResponse(new Uint8Array(bytes), { headers });
}
