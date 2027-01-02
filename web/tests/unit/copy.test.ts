// ut_SiteCopy: every screen word from web/wording/en.json (spec-122 R14).
import { describe, expect, it } from "vitest";

import serviceCodes from "@/contract/errors.json";
import { forError, has, keys, t } from "@/lib/copy";
import { ApiError } from "@/lib/errors";

describe("t", () => {
  it("fills values and picks plurals", () => {
    expect(t("albums.picked", { n: 1 })).toBe("1 photo picked");
    expect(t("albums.picked", { n: 46 })).toBe("46 photos picked");
    expect(t("album.saveBest", { n: 30 })).toBe("Save Best 30");
  });

  it("fails loudly on a missing key", () => {
    expect(() => t("nope.nothing")).toThrow(/no words/);
  });

  it("has words for every album state the service sends", () => {
    for (const state of ["queued", "staging", "running", "loading", "done", "failed"]) {
      expect(has(`states.${state}`)).toBe(true);
    }
  });
});

describe("forError", () => {
  it("uses the site's words for a code, never the service's message", () => {
    expect(forError(new ApiError(404, "not_found"))).toBe(t("errors.not_found"));
    expect(forError(new ApiError(500, "weird_code"))).toBe(t("errors.unknown"));
    expect(forError(new Error("boom"))).toBe(t("errors.unknown"));
  });

  it("has words for every code the client can produce", () => {
    for (const code of ["bad_request", "sign_in_again", "forbidden", "not_found", "not_ready", "too_large",
      "monthly_limit", "service_down", "bad_name", "busy", "too_late", "bad_type", "spend_cap", "limits_unavailable",
      "name_mismatch", "upload_gone"]) {
      expect(has(`errors.${code}`)).toBe(true);
    }
  });
});

describe("the album service's error codes (R14)", () => {
  // web/contract/errors.json is generated from sim_bench/public_api/errors.py (CODES) by scripts/export_web_contract
  it("every code the service can send has the site's words", () => {
    const codes = Object.keys(serviceCodes);
    expect(codes.length).toBeGreaterThan(30);
    expect(codes.filter((code) => !has(`errors.${code}`))).toEqual([]);
  });

  it("the words come from the site, never the service's message", () => {
    for (const code of Object.keys(serviceCodes)) {
      const words = forError(new ApiError(400, code, "2027-02-01"));
      expect(words, code).toBe(t(`errors.${code}`, { date: "1 Feb 2027" }));
      expect(words).not.toMatch(/[{}]/);
    }
  });
});

describe("upload words", () => {
  it("has a reason for every refusal and words for every blocker the uploader can give", () => {
    for (const r of ["type", "mismatch", "empty", "too_big", "duplicate"]) expect(has(`upload.refusal.${r}`)).toBe(true);
    for (const b of ["nothing", "too_many", "total_too_big", "month_albums", "month_photos"]) expect(has(`upload.blocked.${b}`)).toBe(true);
  });
});

describe("wording file", () => {
  it("uses no developer words in what users read (mock v7 gap G10)", () => {
    const text = keys().map((key) => t(key, { n: 2 })).join(" | ");
    for (const banned of [/\bGPU\b/i, /\bpipeline\b/i, /\bscene\b/i, /\bAPI\b/, /\bjob\b/i, /\bqueue/i]) {
      expect(text).not.toMatch(banned);
    }
  });

  it("every plural has both forms", () => {
    expect(keys().length).toBeGreaterThan(40);
    for (const key of keys()) expect(() => t(key, { n: 2 })).not.toThrow();
  });
});
