// ut_Consent: the first-visit consent rules (spec-122 R3) and the recorded feed's in-memory consent.
import path from "node:path";

import { describe, expect, it } from "vitest";

import { agreedToBoth, needsConsent, nextPath } from "@/lib/consent";
import { RecordedFeed } from "@/lib/recorded";
import { LocalSigner } from "@/lib/signer";

const ROOT = path.join(__dirname, "fixtures", "recorded");

describe("needsConsent", () => {
  it("asks until both face grouping and the beta terms are agreed, as the service does", () => {
    expect(needsConsent({ face_consent: false, terms_accepted_at: null })).toBe(true);
    expect(needsConsent({ face_consent: true, terms_accepted_at: null })).toBe(true);   // an account from before the terms
    expect(needsConsent({ face_consent: false, terms_accepted_at: "2027-01-01" })).toBe(true);   // withdrawn
    expect(needsConsent({ face_consent: true, terms_accepted_at: "2027-01-01" })).toBe(false);
  });
});

describe("nextPath", () => {
  it("goes back only to a path on this site", () => {
    expect(nextPath("/upload")).toBe("/upload");
    expect(nextPath("/account")).toBe("/account");
    for (const bad of ["//evil.example", "https://evil.example", "javascript:alert(1)", "/\\evil", "", null, 3]) {
      expect(nextPath(bad)).toBe("/albums");
    }
  });
});

describe("agreedToBoth", () => {
  const form = (entries: [string, string][]) => {
    const f = new FormData();
    for (const [k, v] of entries) f.append(k, v);
    return f;
  };

  it("needs both boxes", () => {
    expect(agreedToBoth(form([["faces", "on"], ["terms", "on"]]))).toBe(true);
    expect(agreedToBoth(form([["faces", "on"]]))).toBe(false);
    expect(agreedToBoth(form([["terms", "on"]]))).toBe(false);
  });
});

describe("RecordedFeed consent (tester build)", () => {
  const at = Date.parse("2027-01-02T10:00:00Z");
  const feed = () => new RecordedFeed(ROOT, new LocalSigner(), { now: () => at });

  it("the recorded account agreed before the terms existed: its terms date is its consent date", async () => {
    const me = await feed().me();
    expect([me.face_consent, me.terms_accepted_at]).toEqual([true, "2027-01-01T08:19:05"]);
    expect(needsConsent(me)).toBe(false);
  });

  it("withdraw keeps the terms; agreeing again records a new face date and keeps the terms date", async () => {
    const f = feed();
    const off = await f.withdrawFaces();
    expect([off.face_consent, off.face_consent_at, off.terms_accepted_at]).toEqual([false, null, "2027-01-01T08:19:05"]);
    expect(needsConsent(off)).toBe(true);
    const on = await f.agree();
    expect([on.face_consent, on.face_consent_at, on.terms_accepted_at]).toEqual([true, "2027-01-02T10:00:00.000Z", "2027-01-01T08:19:05"]);
    expect((await f.agree()).face_consent_at).toBe("2027-01-02T10:00:00.000Z");   // recorded once, not moved
  });

  it("Start over brings back the recorded consent", async () => {
    const f = feed();
    await f.withdrawFaces();
    f.reset();
    expect((await f.me()).face_consent).toBe(true);
  });
});
