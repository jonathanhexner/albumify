// ut_LegalWords: the site shows exactly the drafts the owner approves (spec-122 R2, R3; owner decision 38).
// specs/122-public-website/legal/*.md -> web/wording/en.json "legal" by scripts/legal_words.mjs.
import { readFileSync } from "node:fs";

import { describe, expect, it } from "vitest";

import { keys, t } from "@/lib/copy";
import { approvedOn, consentBody, consentLabels, legalDoc, type LegalDoc } from "@/lib/docs";
import { DRAFTS, LEGAL_DIR, WORDING, parseDraft, withLegal } from "@/scripts/legal_words.mjs";

const text = (doc: LegalDoc) =>
  [doc.title, ...doc.intro, ...doc.sections.flatMap((s) => [s.heading, ...s.blocks])]
    .map((b) => (typeof b === "string" ? b : "p" in b ? b.p : b.ul.join(" "))).join(" ");

describe("legal words", () => {
  it("wording/en.json holds the drafts as they are (else: node scripts/legal_words.mjs)", () => {
    const current = readFileSync(WORDING, "utf-8").replace(/\r\n/g, "\n");
    expect(withLegal(current, LEGAL_DIR)).toBe(current);
  });

  it("every draft is a draft until the owner approves it, so the banner shows", () => {
    for (const name of Object.keys(DRAFTS) as ("privacy" | "terms" | "faces")[]) {
      expect(legalDoc(name).status).toBe("draft");
      expect(approvedOn(legalDoc(name))).toBeNull();
    }
    expect(approvedOn({ status: "approved 19 Jan 2027" })).toBe("19 Jan 2027");
    expect(approvedOn({ status: "approved" })).toBeNull();
  });

  it("the notes for the owner and a lawyer never reach the site", () => {
    const site = keys().filter((k) => k.startsWith("legal.")).map((k) => t(k)).join(" ");
    expect(site).not.toMatch(/lawyer|site text|Notes for the owner|\bF\d{1,2}\b/i);
  });

  it("parses headings, paragraphs and lists, and refuses a draft without its markers", () => {
    const doc = parseDraft("# T\nStatus: draft\n<!-- site text starts -->\nHi.\n## A\nOne.\n- x\n- y\n<!-- site text ends -->\n## Notes\nno");
    expect(doc).toEqual({ title: "T", status: "draft", intro: [{ p: "Hi." }], sections: [{ heading: "A", blocks: [{ p: "One." }, { ul: ["x", "y"] }] }] });
    expect(() => parseDraft("# T\nStatus: draft\nno markers")).toThrow(/site text/);
    expect(() => parseDraft("no title")).toThrow(/Title/);
  });
});

describe("the privacy page covers what R2 asks for", () => {
  const privacy = text(legalDoc("privacy"));

  it.each([
    ["what is kept and for how long", /deleted 7 days after/],
    ["deleted albums: 30 days then removed", /restore it for 30 days/],
    ["where faces are processed", /Where your photos and faces are processed/],
    ["friends and children in photos", /children/i],
    ["the consent date", /recorded the date/],
    ["a shared link shows photos to anyone who has it", /anyone who has the link/],
    ["spec-123: what a link never shows", /Never the photos left out, your name or email, your other albums/],
    ["spec-123: faces off by default, only named people when on", /Faces and names are off in a shared link/],
    ["spec-123: how a link ends", /stops working at once when you turn it off[^.]*restoring the album does not bring it back/],
    ["face fingerprints: removed with the album, 7 days after last use (SIGHTING-173)",
      /fingerprints and photo scores worked out from its photos are removed with it/],
    ["face fingerprints have a destruction deadline", /fingerprints and photo scores[^.]*deleted once nothing has used them for 7 days/],
  ])("%s", (_, pattern) => {
    expect(privacy).toMatch(pattern);
  });

  it("no longer says face data stays after a delete (the SIGHTING-173 gap is fixed)", () => {
    expect(privacy).not.toMatch(/Not yet removed on delete|OWNER:/);
  });
});

describe("the consent screen's words", () => {
  it("ends with exactly two agreements: face grouping and the beta terms", () => {
    const labels = consentLabels(legalDoc("faces"));
    expect(labels.faces).toMatch(/face grouping/);
    expect(labels.terms).toMatch(/beta terms/);
    expect(consentBody(legalDoc("faces")).sections.some((s) => s.heading === "You agree")).toBe(false);
  });

  it("says nothing about what withdrawing does to albums already made (owner decision pending)", () => {
    const faces = text(legalDoc("faces"));
    expect(faces).toMatch(/withdraw face grouping on the Account page/);
    expect(faces).not.toMatch(/keep their|are removed|is removed/);
  });
});

describe("the owner's review page", () => {
  it("review.md is made from the drafts as they are (else: node scripts/legal_review.mjs, then md2html)", async () => {
    const { REVIEW, reviewMd } = await import("@/scripts/legal_review.mjs");
    expect(readFileSync(REVIEW, "utf-8").replace(/\r\n/g, "\n")).toBe(reviewMd());
    expect(reviewMd()).toMatch(/\| C1 \|[\s\S]*\| C8 \|/);
  });
});
