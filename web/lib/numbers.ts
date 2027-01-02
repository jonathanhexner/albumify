/** The numbers users read, formatted once so every screen shows the same (spec-122 R12): this month's usage, dates,
 * sizes and waits. Words come from wording/en.json through `t`. */
import { t } from "@/lib/copy";
import type { Usage } from "@/lib/types";

const DAY = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
const COUNT = new Intl.NumberFormat("en-GB");

/** "2027-02-01" or an ISO time -> "1 Feb 2027" (UTC: the service's month is UTC). */
export function formatDay(iso: string): string {
  return DAY.format(new Date(iso.length === 10 ? `${iso}T00:00:00Z` : iso));
}

export function count(n: number): string {
  return COUNT.format(n);
}

/** Bytes -> "812 KB", "3.4 MB", "1.2 GB". */
export function size(bytes: number): string {
  const units = ["KB", "MB", "GB"];
  let value = bytes / 1024;
  let unit = 0;
  while (value >= 1000 && unit < units.length - 1) {
    value /= 1024;
    unit += 1;
  }
  return `${value >= 10 || unit === 0 ? Math.round(value) : value.toFixed(1)} ${units[unit]}`;
}

/** Minutes -> "under a minute" / "1 minute" / "12 minutes". */
export function minutes(m: number): string {
  return m < 1 ? t("upload.underMinute") : t("upload.minutes", { n: Math.round(m) });
}

/** The one usage sentence (albums list, upload, account). */
export function usageLine(u: Usage): string {
  return t("usage.line", {
    albums: count(u.albums_used), albumsLimit: count(u.albums_limit),
    photos: count(u.photos_used), photosLimit: count(u.photos_limit), date: formatDay(u.resets_on),
  });
}

export function left(u: Usage): { albums: number; photos: number } {
  return { albums: Math.max(0, u.albums_limit - u.albums_used), photos: Math.max(0, u.photos_limit - u.photos_used) };
}

/** The cost line before an upload counts: "Uses 1 of the 2 albums and 198 of the 2,878 photos you have left". */
export function costLine(n: number, u: Usage): string {
  const l = left(u);
  return t("upload.cost", { albumsLeft: count(l.albums), n: count(n), photosLeft: count(l.photos) });
}

/** The date a deleted album can be restored until, counted from now (shown before it is deleted). */
export function restoreDate(restoreDays: number, now: number = Date.now()): string {
  return formatDay(new Date(now + restoreDays * 24 * 60 * 60 * 1000).toISOString());
}
