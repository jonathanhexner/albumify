/** Who may open what (spec-122 T1.2; Next 16 calls middleware "proxy"). With a Clerk key, every page except the
 * public ones needs a session. Without one (the private tester app, decision 39) requests pass through: the whole
 * deployment sits behind Vercel's login instead. */
import { clerkMiddleware, createRouteMatcher } from "@clerk/nextjs/server";
import { NextResponse, type NextFetchEvent, type NextRequest } from "next/server";

// the landing page, How it works, the legal texts and the examples never need a session (spec-122 R2, R13), nor
// does a share link's page and its two routes (spec-123 R11: /s, /s/open, /s/save)
export const PUBLIC_ROUTES = ["/", "/how", "/privacy", "/terms", "/showcase(.*)", "/s", "/s/(.*)", "/sign-in(.*)", "/sign-up(.*)"];

const isPublic = createRouteMatcher(PUBLIC_ROUTES);
const hasClerk = Boolean(process.env.NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY);

const withClerk = clerkMiddleware(async (auth, request) => {
  if (!isPublic(request)) await auth.protect();
});

export default function proxy(request: NextRequest, event: NextFetchEvent) {
  return hasClerk ? withClerk(request, event) : NextResponse.next();
}

export const config = {
  matcher: ["/((?!_next/static|_next/image|favicon.ico|tester-img).*)"],
};
