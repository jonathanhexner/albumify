/** "Save photo" (spec-122 R8): redirects to a link that downloads the photo's copy without location. */
import { NextResponse } from "next/server";

import { ApiError } from "@/lib/errors";
import { serverFeed } from "@/lib/server_feed";

export const dynamic = "force-dynamic";

export async function GET(request: Request, { params }: { params: Promise<{ id: string; photo: string }> }) {
  const { id, photo } = await params;
  console.info("save photo", { albumId: id, photoId: photo });
  try {
    const link = await serverFeed().saveLink(id, photo);
    return NextResponse.redirect(new URL(link, request.url), { status: 302, headers: { "Cache-Control": "no-store" } });
  } catch (error) {
    console.error("save photo failed", { albumId: id, photoId: photo, error: String(error) });
    const status = error instanceof ApiError ? error.status : 500;
    return new NextResponse(null, { status });
  }
}
