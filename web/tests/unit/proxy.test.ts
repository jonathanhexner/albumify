// ut_PublicRoutes: with sign-in on, the landing page, How it works, the legal texts and the examples open without a
// session; the consent screen and every album page need one (spec-122 R2, R3, R13).
import { createRouteMatcher } from "@clerk/nextjs/server";
import { NextRequest } from "next/server";
import { describe, expect, it } from "vitest";

import { PUBLIC_ROUTES } from "@/proxy";

const isPublic = createRouteMatcher(PUBLIC_ROUTES);
const open = (p: string) => isPublic(new NextRequest(`https://albumify.test${p}`));

describe("public routes", () => {
  it.each(["/", "/how", "/privacy", "/terms", "/showcase/slovakia", "/sign-in", "/s", "/s/open", "/s/save"])("%s opens signed out", (p) => {
    expect(open(p)).toBe(true);
  });

  it.each(["/welcome", "/albums", "/albums/a-1", "/upload", "/account", "/tester/reset", "/privacy-export", "/albums/a-1/share", "/settings", "/sx"])("%s needs a session", (p) => {
    expect(open(p)).toBe(false);
  });
});
