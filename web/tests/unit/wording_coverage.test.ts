// ut_WordingCoverage: every word the site shows comes from web/wording/en.json (spec-122 R14). Each literal key
// passed to t() anywhere in app/, components/ or lib/ must exist, and the new public pages hold no text of their own.
import { readFileSync, readdirSync, statSync } from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

import { has, keys, t, tree } from "@/lib/copy";

const WEB = path.resolve(__dirname, "..", "..");

function files(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const full = path.join(dir, name);
    if (statSync(full).isDirectory()) return files(full);
    return /\.tsx?$/.test(name) ? [full] : [];
  });
}

const SOURCES = ["app", "components", "lib"].flatMap((d) => files(path.join(WEB, d)));

function literalKeys(source: string): string[] {
  const code = source.replace(/\/\*[\s\S]*?\*\//g, "");   // a doc comment may show an example call
  return [...code.matchAll(/\bt\(\s*"([a-zA-Z0-9_.]+)"/g)].map((m) => m[1]);
}

/** Letters sitting as JSX text (between a closing > and the next <), outside comments and expressions. */
function strayText(source: string): string[] {
  const code = source.replace(/\/\*[\s\S]*?\*\//g, "").replace(/\/\/.*$/gm, "");
  return [...code.matchAll(/>\s*([A-Za-z][^<>{}]*?)\s*</g)].map((m) => m[1]).filter((s) => /[A-Za-z]{3,}/.test(s));
}

describe("wording coverage", () => {
  it("every literal t() key in the site's code has words", () => {
    const missing = SOURCES.flatMap((file) =>
      literalKeys(readFileSync(file, "utf-8")).filter((k) => !has(k)).map((k) => `${path.relative(WEB, file)}: ${k}`));
    expect(SOURCES.length).toBeGreaterThan(40);
    expect(missing).toEqual([]);
  });

  it("the footer, landing, How it works, consent and example words are all there", () => {
    for (const key of ["site.privacy", "site.terms", "site.how", "site.home", "site.openApp", "landing.title",
      "landing.examplesSoon", "how.title", "legal.banner", "welcome.agree", "welcome.notNow", "showcase.readOnly",
      "account.withdraw", "account.withdrawNote", "account.agreeAgain"]) {
      expect(has(key), key).toBe(true);
    }
    expect(tree<unknown[]>("landing.steps")).toHaveLength(3);
    expect(tree<unknown[]>("how.sections").length).toBeGreaterThanOrEqual(5);
  });

  it.each(["app/page.tsx", "app/how/page.tsx", "app/privacy/page.tsx", "app/terms/page.tsx", "app/welcome/page.tsx",
    "app/showcase/[slug]/page.tsx", "components/SiteFooter.tsx", "components/DraftBanner.tsx",
    "components/LegalPage.tsx", "components/Doc.tsx", "app/account/page.tsx"])("%s has no screen words of its own", (rel) => {
    expect(strayText(readFileSync(path.join(WEB, rel), "utf-8"))).toEqual([]);
  });

  it("the withdraw note stays neutral: says what happens today, promises nothing about the pending decision", () => {
    expect(t("account.withdrawNote")).toMatch(/^Today/);
    expect(t("account.withdrawNote")).not.toMatch(/will be|we will|forever|permanently/i);
    expect(keys().length).toBeGreaterThan(100);
  });
});
