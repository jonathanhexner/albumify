/** An album's state for the progress screen's poller (spec-122 R5): the album-service answer, never cached. */
import { NextResponse } from "next/server";

import { ApiError } from "@/lib/errors";
import { serverFeed } from "@/lib/server_feed";

export const dynamic = "force-dynamic";

export async function GET(_request: Request, { params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  try {
    const album = await serverFeed().album(id);
    return NextResponse.json(album, { headers: { "Cache-Control": "no-store" } });
  } catch (error) {
    console.error("album state failed", { albumId: id, error: String(error) });
    return new NextResponse(null, { status: error instanceof ApiError ? error.status : 500 });
  }
}
