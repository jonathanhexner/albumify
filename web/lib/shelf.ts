/** The delete / restore story for the recorded feed (spec-122 R6, R11), kept in memory, with the album service's
 * rules: an album still being made can't be deleted (409 `busy`); a deleted album is hidden from every read and can
 * be restored for `restoreDays` (then 410 `too_late`); "delete for good now" removes it at once. */
import { ApiError } from "@/lib/errors";
import { isFinal } from "@/lib/states";
import type { Album } from "@/lib/types";

const DAY_MS = 24 * 60 * 60 * 1000;

/** The typed confirm for "delete for good": the album's name, spaces tidied, case ignored (R11). */
export function nameMatches(typed: string, name: string): boolean {
  const tidy = (s: string) => s.replace(/\s+/g, " ").trim().toLocaleLowerCase();
  return tidy(typed) !== "" && tidy(typed) === tidy(name);
}

export class DeletionLedger {
  private readonly deleted = new Map<string, number>();
  private readonly gone = new Set<string>();

  constructor(
    private readonly restoreDays: number,
    private readonly now: () => number = () => Date.now(),
  ) {}

  /** Neither deleted nor gone: the album shows in lists and reads. */
  isShown(id: string): boolean {
    return !this.deleted.has(id) && !this.gone.has(id);
  }

  delete(album: Album): void {
    if (!isFinal(album.state)) throw new ApiError(409, "busy");
    this.deleted.set(album.job_id, this.now());
    console.info("tester album deleted", { albumId: album.job_id });
  }

  restore(id: string): void {
    const at = this.deleted.get(id);
    if (at === undefined) throw new ApiError(404, "not_found");
    if (this.now() > at + this.restoreDays * DAY_MS) throw new ApiError(410, "too_late");
    this.deleted.delete(id);
    console.info("tester album restored", { albumId: id });
  }

  /** From the Deleted list, or straight from the album (the dialog's "delete for good now"). */
  deleteForGood(album: Album): void {
    if (!isFinal(album.state)) throw new ApiError(409, "busy");
    this.deleted.delete(album.job_id);
    this.gone.add(album.job_id);
    console.info("tester album deleted for good", { albumId: album.job_id });
  }

  isGone(id: string): boolean {
    return this.gone.has(id);
  }

  /** The deleted albums that can still be restored, with `deleted_at` and `restore_until`, newest first. */
  listDeleted(albums: Album[]): Album[] {
    const byId = new Map(albums.map((a) => [a.job_id, a]));
    return [...this.deleted.entries()]
      .filter(([id, at]) => byId.has(id) && this.now() <= at + this.restoreDays * DAY_MS)
      .sort((a, b) => b[1] - a[1])
      .map(([id, at]) => ({
        ...byId.get(id)!,
        deleted_at: new Date(at).toISOString(),
        restore_until: new Date(at + this.restoreDays * DAY_MS).toISOString(),
      }));
  }
}
