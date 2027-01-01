/** Photos grouped by moment for the album grid (spec-122 R7). A moment is the album service's `scene` (shown as
 * scene + 1); a photo with no scene stands on its own. Moments are placed by their first dated photo, days get a
 * heading, and moments with no date at all go last under "No date". `taken_at` is the camera's local time, so it
 * is read as written, never shifted to a time zone. */
import type { Photo } from "@/lib/types";

export interface Moment {
  key: string;
  scene: number | null;
  day: string | null;      // "2025-08-22", null = no date
  time: string | null;     // "19:42"
  photos: Photo[];
}

export interface Day {
  day: string | null;
  moments: Moment[];
}

export function groupMoments(photos: Photo[]): Day[] {
  const byKey = new Map<string, Photo[]>();
  for (const photo of photos) {
    const key = photo.scene === null ? `solo:${photo.photo_id}` : `scene:${photo.scene}`;
    byKey.set(key, [...(byKey.get(key) ?? []), photo]);
  }
  const moments = [...byKey.entries()].map(([key, group]) => toMoment(key, group));
  moments.sort(byTime);
  return toDays(moments);
}

function toMoment(key: string, group: Photo[]): Moment {
  const ordered = [...group].sort((a, b) => compare(a.taken_at, b.taken_at));
  const first = ordered[0].taken_at;
  return {
    key,
    scene: ordered[0].scene,
    day: first ? first.slice(0, 10) : null,
    time: first ? first.slice(11, 16) : null,
    photos: ordered,
  };
}

/** Plain string order (ISO times sort as text); no value sorts last. */
function compare(a: string | null, b: string | null): number {
  if (a === b) return 0;
  if (a === null) return 1;
  if (b === null) return -1;
  return a < b ? -1 : 1;
}

function stamp(m: Moment): string | null {
  return m.day ? `${m.day}T${m.time ?? ""}` : null;
}

function byTime(a: Moment, b: Moment): number {
  return compare(stamp(a), stamp(b)) || (a.scene ?? 1e9) - (b.scene ?? 1e9);
}

function toDays(moments: Moment[]): Day[] {
  const days: Day[] = [];
  for (const moment of moments) {
    const last = days[days.length - 1];
    if (last && last.day === moment.day) last.moments.push(moment);
    else days.push({ day: moment.day, moments: [moment] });
  }
  return days;
}

/** The photos in the order the grid shows them (the photo view walks this order). */
export function gridOrder(days: Day[]): Photo[] {
  return days.flatMap((d) => d.moments.flatMap((m) => m.photos));
}

const WEEKDAYS = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];
const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
  "November", "December"];

/** "2025-08-22" -> "Friday 22 August 2025" (computed from the digits, no time zone). */
export function dayLabel(day: string): string {
  const [y, m, d] = day.split("-").map(Number);
  const weekday = WEEKDAYS[new Date(Date.UTC(y, m - 1, d)).getUTCDay()];
  return `${weekday} ${d} ${MONTHS[m - 1]} ${y}`;
}

/** "2025-08-22T19:57:16" -> "Fri 22 Aug 2025, 19:57"; null -> null. */
export function takenLabel(takenAt: string | null): string | null {
  if (!takenAt) return null;
  const full = dayLabel(takenAt.slice(0, 10)).split(" ");
  return `${full[0].slice(0, 3)} ${full[1]} ${full[2].slice(0, 3)} ${full[3]}, ${takenAt.slice(11, 16)}`;
}
