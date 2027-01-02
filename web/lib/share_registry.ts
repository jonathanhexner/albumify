/** The tester build's share links (spec-123, decision 30): the recorded feed makes, changes and drops them; the
 * viewer's sealed source (lib/shared.ts) reads them. Kept on globalThis like the feed itself, because Next bundles
 * pages, route handlers and server actions in separate module layers. Holds only what a link needs: the trip
 * folder it shows, its size, hidden photos, people switch and dates, plus the tester's person names (renames are
 * kept here so a link with people on shows the names the tester gave). Nothing here imports a feed or a client. */

export interface RegisteredShare {
  token: string;
  albumId: string;
  /** the recorded trip folder whose files the link shows */
  trip: string;
  best: number;
  hidden: string[];
  people: boolean;
  createdAt: string;
  expiresAt: string | null;
}

export class ShareRegistry {
  private readonly byToken = new Map<string, RegisteredShare>();
  /** `<albumId>/<personId>` -> the name the tester gave */
  readonly names = new Map<string, string>();

  put(share: RegisteredShare): void {
    this.drop(share.albumId);
    this.byToken.set(share.token, share);
  }

  /** The link for `token`, or null when there is none or it expired at `now`. */
  get(token: string, now: number): RegisteredShare | null {
    const share = this.byToken.get(token) ?? null;
    if (share?.expiresAt && Date.parse(share.expiresAt) <= now) return null;
    return share;
  }

  byAlbum(albumId: string): RegisteredShare | null {
    return [...this.byToken.values()].find((s) => s.albumId === albumId) ?? null;
  }

  /** Turn the album's link off (or forget it with the album). */
  drop(albumId: string): void {
    for (const [token, share] of this.byToken) if (share.albumId === albumId) this.byToken.delete(token);
  }

  clear(): void {
    this.byToken.clear();
    this.names.clear();
  }
}

const slot = globalThis as typeof globalThis & { __albumifyShares?: ShareRegistry };

export function shareRegistry(): ShareRegistry {
  slot.__albumifyShares ??= new ShareRegistry();
  return slot.__albumifyShares;
}
