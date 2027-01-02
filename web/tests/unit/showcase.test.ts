// ut_Showcase: example albums are sealed off from private data (spec-122 R13). The example source and the example
// page reach no album feed, no signed-in client and no session through their imports (followed transitively), and
// the source reads only its own listed folders, only the picks.
import { existsSync, readFileSync } from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

import { ShowcaseSource, showcaseFromEnv } from "@/lib/showcase";
import { LocalSigner } from "@/lib/signer";

const WEB = path.resolve(__dirname, "..", "..");
const ROOT = path.join(__dirname, "fixtures", "showcase");

function resolve(spec: string): string | null {
  if (!spec.startsWith("@/")) return null;
  const base = path.join(WEB, spec.slice(2));
  return [".ts", ".tsx"].map((ext) => base + ext).find((file) => existsSync(file)) ?? null;
}

/** Every module specifier reachable from `entry` through its imports (site modules followed, packages listed). */
function reach(entry: string, seen = new Set<string>()): Set<string> {
  const source = readFileSync(entry, "utf-8");
  for (const m of source.matchAll(/from\s+["']([^"']+)["']|import\(\s*["']([^"']+)["']\s*\)/g)) {
    const spec = m[1] ?? m[2];
    if (seen.has(spec)) continue;
    seen.add(spec);
    const file = resolve(spec);
    if (file) reach(file, seen);
  }
  return seen;
}

// no album feed instance, no signed-in client, no session. lib/feed itself (the interface and the env switch, no
// runtime imports) is allowed for the page only, because the tester ribbon reads the switch.
const CLIENT = /^@\/lib\/(api|server_feed|recorded|simulator|shelf|consent_gate)$|^@clerk\/|^next\/headers$/;

describe("example albums are sealed (R13)", () => {
  it("lib/showcase.ts reaches no feed at all, no client and no session", () => {
    const reached = [...reach(path.join(WEB, "lib/showcase.ts"))];
    expect(reached).toContain("aws4fetch");   // the walk does follow imports (showcase -> signer -> aws4fetch)
    expect(reached.filter((spec) => CLIENT.test(spec) || spec === "@/lib/feed")).toEqual([]);
  });

  it("the example page reaches no signed-in client and no album feed instance", () => {
    const reached = [...reach(path.join(WEB, "app/showcase/[slug]/page.tsx"))];
    expect(reached).toContain("@/lib/showcase");
    expect(reached.filter((spec) => CLIENT.test(spec))).toEqual([]);
    expect(readFileSync(path.join(WEB, "lib/feed.ts"), "utf-8")).not.toMatch(/^import (?!type)/m);
  });

  it("the landing page reaches no signed-in client and no album feed instance", () => {
    const reached = [...reach(path.join(WEB, "app/page.tsx"))];
    expect(reached).toContain("@/lib/showcase");
    expect(reached.filter((spec) => /^@\/lib\/(api|server_feed|recorded)$|^@clerk\//.test(spec))).toEqual([]);
  });
});

describe("ShowcaseSource", () => {
  const source = () => new ShowcaseSource(ROOT, ["trip-a", "not-there"], new LocalSigner());

  it("lists the examples whose files are there, skipping a missing one", async () => {
    expect((await source().list()).map((a) => a.slug)).toEqual(["trip-a"]);
  });

  it("shows only the picks that have a copy, each with its reason, and no people", async () => {
    const album = await source().album("trip-a");
    expect(album.photos.map((p) => [p.photo_id, p.reason])).toEqual([["a1", "Sharpest of 3 nearly the same"], ["a2", "Best of this moment"]]);
    expect(album.photos[0].url).toBe("/tester-img/trip-a/img/display/a1.jpg");
    expect(album).not.toHaveProperty("people");
    expect([album.n_photos, album.n_picks]).toEqual([4, 2]);
  });

  it("reads nothing outside the listed examples", async () => {
    for (const slug of ["../recorded", "alpha", "TRIP-A", "trip-a/../x", ""]) {
      await expect(source().album(slug)).rejects.toThrow(/no example/);
    }
  });

  it("the public build has no examples until the owner picks them; the tester build shows one recorded trip", () => {
    const live = showcaseFromEnv({});
    expect([live.root, live.slugs, live.standIn]).toEqual([null, [], false]);
    const tester = showcaseFromEnv({ ALBUMIFY_FEED: "recorded", ALBUMIFY_RECORDED_DIR: "D:/rec" });
    expect([tester.root, tester.slugs, tester.standIn]).toEqual(["D:/rec", ["budapest"], true]);
    const chosen = showcaseFromEnv({ ALBUMIFY_SHOWCASE_DIR: "/ex", ALBUMIFY_SHOWCASE_TRIPS: "slovakia, austria" });
    expect([chosen.root, chosen.slugs, chosen.standIn]).toEqual(["/ex", ["slovakia", "austria"], false]);
  });
});
