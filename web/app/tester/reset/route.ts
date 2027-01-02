/** Tester build only: "Start over" clears what the recorded feed keeps in memory (made albums, deletes, renames),
 * then goes back to Albums. With the live feed this route does not exist (404). */
import { NextResponse } from "next/server";

import { feedKind } from "@/lib/feed";
import { serverFeed } from "@/lib/server_feed";

export const dynamic = "force-dynamic";

interface Resettable {
  reset(): void;
}

// checked by shape, not `instanceof`: the shared feed may have been made by another module layer's copy of the class
function resettable(feed: object): feed is Resettable {
  return typeof (feed as Partial<Resettable>).reset === "function";
}

export async function POST(request: Request) {
  const feed = feedKind(process.env) === "recorded" ? serverFeed() : null;
  if (!feed || !resettable(feed)) return new NextResponse(null, { status: 404 });
  feed.reset();
  return NextResponse.redirect(new URL("/albums", request.url), { status: 303 });
}
