/** What a share link shows, for the signed-out viewer (spec-123 R2, R11, R12). Sealed like the examples: this
 * module imports no album feed, no signed-in client and no session (checked by tests/unit/shared.test.ts), so the
 * viewer's page can reach nothing private by construction.
 *
 *  - `LiveShared`: the album service's share routes, without any sign-in token; the token goes in the body, never
 *    in a URL, so no request log holds it.
 *  - `RecordedShared` (tester build): the links the recorded feed put in the `ShareRegistry`, over the recorded
 *    files: the Best N picks minus hidden ones, renumbered; with people on, the people the tester named.
 *
 * `album` answers null for a link that is off, expired or unknown (one answer for all); `SharedBusy` when the
 * service says the link was opened too often just now. */
import { readFile } from "node:fs/promises";
import path from "node:path";

import { shareRegistry, type RegisteredShare, type ShareRegistry } from "@/lib/share_registry";
import { signerFromEnv, type LinkSigner } from "@/lib/signer";
import type { SharedAlbum, SharedPerson, SharedPhoto } from "@/lib/types";

export interface SharedSource {
  album(token: string): Promise<SharedAlbum | null>;
  /** a short-lived link that downloads the link's n-th photo (named by its date), or null */
  saveLink(token: string, n: number): Promise<string | null>;
}

/** The service asks the viewer to wait (429). */
export class SharedBusy extends Error {}

const TOKEN = /^[A-Za-z0-9_-]{16,64}$/;
const LINK_MINUTES = 30;   // configs/public.yaml share_link_minutes (the tester's links are signed the same way)

export function wellFormed(token: string): boolean {
  return TOKEN.test(token);
}

/** "20250822_195716.jpg" from the capture time, else "photo_07.jpg" (the service's `saved_name`). */
export function savedName(photo: Pick<SharedPhoto, "n" | "taken_at">): string {
  const digits = (photo.taken_at ?? "").replace(/\D/g, "");
  return digits.length >= 14 ? `${digits.slice(0, 8)}_${digits.slice(8, 14)}.jpg` : `photo_${String(photo.n).padStart(2, "0")}.jpg`;
}

type Fetch = typeof fetch;

/** spec-128 R9 (spec-123 F1): who is asking, for the service's miss limit. The site's server sends the viewer's
 * address with the site key the service shares (`ALBUMIFY_SITE_KEY`, server side only); without a key, nothing. */
export interface Forwarded {
  siteKey?: string;
  viewer?: string;
}

export function forwardedHeaders(fwd: Forwarded): Record<string, string> {
  return fwd.siteKey && fwd.viewer ? { "X-Albumify-Site-Key": fwd.siteKey, "X-Albumify-Viewer": fwd.viewer } : {};
}

export class LiveShared implements SharedSource {
  constructor(
    private readonly baseUrl: string,
    private readonly fetcher: Fetch = fetch,
    private readonly forwarded: Forwarded = {},
  ) {}

  album(token: string): Promise<SharedAlbum | null> {
    return this.post<SharedAlbum>("/v1/shared/album", { token });
  }

  async saveLink(token: string, n: number): Promise<string | null> {
    return (await this.post<{ url: string }>("/v1/shared/save", { token, n }))?.url ?? null;
  }

  private async post<T>(route: string, body: object): Promise<T | null> {
    if (!wellFormed((body as { token: string }).token)) return null;
    const response = await this.fetcher(`${this.baseUrl}${route}`, {
      method: "POST",
      // never an Authorization; the viewer's address only with the site key (spec-128 R9)
      headers: { Accept: "application/json", "Content-Type": "application/json", ...forwardedHeaders(this.forwarded) },
      body: JSON.stringify(body),
      cache: "no-store",
    });
    if (response.status === 404) return null;
    if (response.status === 429) throw new SharedBusy("too many opens just now");
    if (!response.ok) throw new Error(`share: the album service answered ${response.status}`);
    return (await response.json()) as T;
  }
}

interface RecordedPhoto {
  photo_id: string;
  picked: boolean;
  reason: string;
  scene: number | null;
  taken_at: string | null;
  display_url: string | null;
  view_url: string | null;
}

interface RecordedPerson {
  person_id: string;
  name: string | null;
  image_count: number;
  crop_url: string | null;
}

export class RecordedShared implements SharedSource {
  constructor(
    readonly root: string,
    private readonly signer: LinkSigner,
    private readonly registry: ShareRegistry = shareRegistry(),
    private readonly now: () => number = () => Date.now(),
  ) {}

  async album(token: string): Promise<SharedAlbum | null> {
    const share = wellFormed(token) ? this.registry.get(token, this.now()) : null;
    if (!share) return null;
    const [album, photos, people] = await Promise.all([
      this.read<{ name: string | null }>(share.trip, "album.json"),
      this.photos(share),
      share.people ? this.people(share) : Promise.resolve([]),
    ]);
    const signed = await Promise.all(photos.map(async (p) => ({
      n: p.n, reason: p.reason, scene: p.scene, taken_at: p.taken_at,
      display_url: await this.link(share.trip, p.display_url), view_url: await this.link(share.trip, p.view_url),
    })));
    return {
      name: album.name ?? "", best: share.best, n_shown: signed.length, expires_at: share.expiresAt,
      links_expire_at: new Date(this.now() + LINK_MINUTES * 60_000).toISOString(), photos: signed, people,
    };
  }

  async saveLink(token: string, n: number): Promise<string | null> {
    const share = wellFormed(token) ? this.registry.get(token, this.now()) : null;
    const photo = share ? (await this.photos(share))[n - 1] : undefined;
    const rel = photo?.view_url ?? photo?.display_url;
    return share && photo && rel ? this.signer.sign(`${share.trip}/${rel}`, savedName(photo)) : null;
  }

  /** The link's photos with their recorded (unsigned) image paths, numbered 1..n. */
  private async photos(share: RegisteredShare): Promise<(SharedPhoto & { display_url: string | null })[]> {
    const page = await this.read<{ photos: RecordedPhoto[] }>(share.trip, `photos_best_${share.best}.json`);
    const hidden = new Set(share.hidden);
    return page.photos.filter((p) => p.picked && !hidden.has(p.photo_id)).map((p, i) => ({
      n: i + 1, reason: p.reason, scene: p.scene, taken_at: p.taken_at, display_url: p.display_url, view_url: p.view_url,
    }));
  }

  /** The people the tester named (recorded people carry no names of their own). */
  private async people(share: RegisteredShare): Promise<SharedPerson[]> {
    const people = await this.read<RecordedPerson[]>(share.trip, "people.json");
    const named = people.map((p) => ({ p, name: this.registry.names.get(`${share.albumId}/${p.person_id}`) ?? p.name }))
      .filter((x): x is { p: RecordedPerson; name: string } => Boolean(x.name));
    return Promise.all(named.map(async ({ p, name }) => ({
      name, n_photos: p.image_count, crop_url: await this.link(share.trip, p.crop_url),
    })));
  }

  private async link(trip: string, rel: string | null): Promise<string | null> {
    return rel ? this.signer.sign(`${trip}/${rel}`) : null;
  }

  private async read<T>(trip: string, file: string): Promise<T> {
    return JSON.parse(await readFile(path.join(this.root, trip, "api", file), "utf-8")) as T;
  }
}

/** The live service at `ALBUMIFY_API_URL`, or the tester's registry when `ALBUMIFY_FEED=recorded` (read here, not
 * through lib/feed: this module imports no feed). */
export function sharedFromEnv(env: Record<string, string | undefined> = process.env, viewer?: string): SharedSource {
  if (env.ALBUMIFY_FEED === "recorded") {
    const root = env.ALBUMIFY_RECORDED_DIR || path.join(process.cwd(), ".tester-data");
    return new RecordedShared(root, signerFromEnv(env));
  }
  const base = env.ALBUMIFY_API_URL;
  if (!base) throw new Error("ALBUMIFY_API_URL is not set (or set ALBUMIFY_FEED=recorded)");
  return new LiveShared(base.replace(/\/$/, ""), fetch, { siteKey: env.ALBUMIFY_SITE_KEY, viewer });
}
