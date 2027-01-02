// ut_Numbers: the numbers every screen shows the same way (spec-122 R12): usage, cost line, dates, sizes, waits.
import { describe, expect, it } from "vitest";

import { forError, t } from "@/lib/copy";
import { ApiError } from "@/lib/errors";
import { costLine, formatDay, minutes, restoreDate, size, usageLine } from "@/lib/numbers";
import type { Usage } from "@/lib/types";

const u: Usage = { albums_used: 1, albums_limit: 3, photos_used: 122, photos_limit: 3000, resets_on: "2027-02-01" };

describe("numbers", () => {
  it("one usage sentence with the reset day", () => {
    expect(usageLine(u)).toBe("This month: 1 of 3 albums, 122 of 3,000 photos. Resets 1 Feb 2027.");
  });

  it("the cost line counts what is left, not what is used", () => {
    expect(costLine(812, u)).toBe("Uses 1 of the 2 albums and 812 of the 2,878 photos you have left this month.");
  });

  it("dates in UTC, sizes and waits in plain words", () => {
    expect(formatDay("2027-01-31T23:30:00Z")).toBe("31 Jan 2027");
    expect([size(812 * 1024), size(3.4 * 1024 * 1024), size(1.25 * 1024 ** 3)]).toEqual(["812 KB", "3.4 MB", "1.3 GB"]);
    expect([minutes(0.4), minutes(1), minutes(12.2)]).toEqual(["under a minute", "about 1 minute", "about 12 minutes"]);
    expect(restoreDate(30, Date.parse("2027-01-02T10:00:00Z"))).toBe("1 Feb 2027");
  });

  it("limit errors name the day they reset; without a day they still read well", () => {
    expect(forError(new ApiError(429, "monthly_limit", "2027-02-01"))).toBe("You've used this month's albums. You can make more from 1 Feb 2027.");
    expect(forError(new ApiError(429, "monthly_limit"))).toBe(t("errors.monthly_limit_nodate"));
    expect(forError(new ApiError(503, "spend_cap"))).toBe(t("errors.spend_cap_nodate"));
    expect(forError(new ApiError(409, "busy"))).toBe("You can delete it once it's ready.");
  });
});
