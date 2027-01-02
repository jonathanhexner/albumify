/** The recorded feed (spec-122 R1, decision 30): the website running on recorded albums. It answers the feed
 * interfaces from the exact public-API bodies in a recorded folder (D:\albumify-recorded\README.md):
 *   api/albums.json, api/me.json, api/checks.json, <trip>/api/{album,people,photos_*}.json
 * A trip listed in albums.json whose folder is not there yet is skipped. Image links in the bodies are relative to
 * the trip folder and are resolved by a `LinkSigner`. Writes are not recorded, so they are kept in memory: renames,
 * the delete / restore story (`DeletionLedger`) and uploads played through by `UploadSimulator` (their albums show
 * the recorded trip with the fewest photos). Upload limits are the service's own (web/contract/limits.json).
 * Consent (R3) is kept in memory too: the recorded account agreed to face grouping before the beta terms existed,
 * so its terms date is taken to be its consent date; withdrawing and agreeing again change only this copy.
 * Share links (spec-123) live in the `ShareRegistry`, which the viewer's sealed source reads; deleting an album
 * drops its link, as the service does. */
import { randomBytes } from "node:crypto";
import { readFile } from "node:fs/promises";
import path from "node:path";

import type { Feed } from "@/lib/feed";
import { ApiError } from "@/lib/errors";
import { SERVICE_LIMITS } from "@/lib/limits";
import { shareRegistry, type ShareRegistry } from "@/lib/share_registry";
import { DeletionLedger } from "@/lib/shelf";
import type { LinkSigner } from "@/lib/signer";
import { UploadSimulator, isSimulated } from "@/lib/simulator";
import type {
  Album, Best, FileSpec, Me, Person, PhotosPage, Resigned, ShareLink, ShareSettings, UploadComplete, UploadLimits,
  UploadTicket,
} from "@/lib/types";
import { BEST_SIZES, SHARE_EXPIRY_DAYS } from "@/lib/types";

export const MAX_NAME = 60;
export const LIMITS: UploadLimits = SERVICE_LIMITS;

/** The consent dates as the tester changed them; undefined = as recorded. */
interface Consent {
  face: string | null;
  terms: string | null;
}

interface Checks {
  trips?: Record<string, { run_id?: string }>;
}

export interface RecordedOptions {
  /** how long a simulated upload takes from queued to done */
  simSeconds: number;
  now: () => number;
}

const DEFAULTS: RecordedOptions = { simSeconds: 45, now: () => Date.now() };

function tag(): string {
  return Math.random().toString(36).slice(2, 8);
}

export class RecordedFeed implements Feed {
  private readonly cache = new Map<string, Promise<unknown>>();
  private readonly shares: ShareRegistry = shareRegistry();
  private readonly names = this.shares.names;
  private readonly options: RecordedOptions;
  private consent: Consent | undefined;
  simulator: UploadSimulator;
  shelf: DeletionLedger;

  constructor(
    readonly root: string,
    private readonly signer: LinkSigner,
    options: Partial<RecordedOptions> = {},
  ) {
    this.options = { simSeconds: options.simSeconds ?? DEFAULTS.simSeconds, now: options.now ?? DEFAULTS.now };
    this.simulator = new UploadSimulator({ seconds: this.options.simSeconds, now: this.options.now, limits: LIMITS, tag });
    this.shelf = new DeletionLedger(LIMITS.restore_days, this.options.now);
  }

  /** Tester "Start over": forget every made album, delete and rename (the month's usage goes back too). */
  reset(): void {
    this.shares.clear();            // links and the names they show
    this.consent = undefined;
    this.simulator = new UploadSimulator({ seconds: this.options.simSeconds, now: this.options.now, limits: LIMITS, tag });
    this.shelf = new DeletionLedger(LIMITS.restore_days, this.options.now);
    console.info("tester data reset", { root: this.root });
  }

  async me(): Promise<Me> {
    const me = await this.read<Me>("api/me.json");
    const used = this.simulator.used();
    const usage = me.usage && {
      ...me.usage,
      albums_used: me.usage.albums_used + used.albums,
      photos_used: me.usage.photos_used + used.photos,
    };
    const consent = this.consent ?? { face: me.face_consent_at, terms: me.terms_accepted_at ?? me.face_consent_at };
    return {
      ...me, usage, limits: LIMITS,
      face_consent: consent.face !== null, face_consent_at: consent.face, terms_accepted_at: consent.terms,
    };
  }

  // --- ConsentDesk (R3), in memory: each date recorded once, as the service does ---

  async agree(): Promise<Me> {
    const now = new Date(this.options.now()).toISOString();
    const { face_consent_at, terms_accepted_at } = await this.me();
    this.consent = { face: face_consent_at ?? now, terms: terms_accepted_at ?? now };
    return this.me();
  }

  async withdrawFaces(): Promise<Me> {
    const { terms_accepted_at } = await this.me();
    this.consent = { face: null, terms: terms_accepted_at ?? null };
    return this.me();
  }

  async albums(): Promise<Album[]> {
    return (await this.everyAlbum()).filter((a) => this.shelf.isShown(a.job_id));
  }

  async album(id: string): Promise<Album> {
    if (!this.shelf.isShown(id)) throw new ApiError(404, "not_found");
    return this.anyAlbum(id);
  }

  async photos(id: string, best: Best): Promise<PhotosPage> {
    const trip = await this.trip(id);
    const page = await this.body<PhotosPage>(trip, best === "all" ? "photos_all.json" : `photos_best_${best}.json`);
    const photos = await Promise.all(
      page.photos.map(async (p) => ({
        ...p,
        display_url: await this.link(trip, p.display_url),
        view_url: await this.link(trip, p.view_url),
      })),
    );
    return { ...page, photos };
  }

  async people(id: string): Promise<Person[]> {
    const trip = await this.trip(id);
    const people = await this.body<Person[]>(trip, "people.json");
    return Promise.all(
      people.map(async (p) => ({
        ...p,
        name: this.names.get(`${id}/${p.person_id}`) ?? p.name,
        crop_url: await this.link(trip, p.crop_url),
      })),
    );
  }

  async renamePerson(id: string, personId: string, name: string): Promise<Person[]> {
    const clean = name.replace(/\s+/g, " ").trim();
    if (!clean || clean.length > MAX_NAME) throw new ApiError(422, "bad_name");
    const people = await this.people(id);
    if (!people.some((p) => p.person_id === personId)) throw new ApiError(404, "not_found");
    this.names.set(`${id}/${personId}`, clean);
    return this.people(id);
  }

  async saveLink(id: string, photoId: string): Promise<string> {
    const trip = await this.trip(id);
    const all = await this.body<PhotosPage>(trip, "photos_all.json");
    const photo = all.photos.find((p) => p.photo_id === photoId);
    const rel = photo?.view_url ?? photo?.display_url;
    if (!rel) throw new ApiError(404, "not_found");
    return this.signer.sign(`${trip}/${rel}`, `${photoId}.jpg`);
  }

  // --- AlbumShelf (R6, R11) ---

  async deletedAlbums(): Promise<Album[]> {
    return this.shelf.listDeleted(await this.everyAlbum());
  }

  async deleteAlbum(id: string): Promise<void> {
    this.shelf.delete(await this.album(id));
    this.shares.drop(id);                                   // restoring never brings a link back
  }

  async restoreAlbum(id: string): Promise<Album> {
    this.shelf.restore(id);
    return this.album(id);
  }

  async deleteForGood(id: string): Promise<void> {
    if (this.shelf.isGone(id)) throw new ApiError(404, "not_found");
    this.shelf.deleteForGood(await this.anyAlbum(id));
    this.shares.drop(id);
  }

  // --- ShareDesk (spec-123), in the registry ---

  async share(id: string): Promise<ShareLink> {
    await this.album(id);
    const link = this.shares.byAlbum(id);
    if (!link) return { active: false, token: null, best: 30, people: false, hidden: [], created_at: null, expires_at: null };
    return { active: true, token: link.token, best: link.best, people: link.people, hidden: [...link.hidden], created_at: link.createdAt, expires_at: link.expiresAt };
  }

  async setShare(id: string, settings: ShareSettings): Promise<ShareLink> {
    const album = await this.album(id);
    if (album.state === "failed") throw new ApiError(409, "album_failed");
    if (album.state !== "done") throw new ApiError(409, "not_ready");
    checkShare(settings);
    const trip = await this.trip(id);
    const known = new Set((await this.body<PhotosPage>(trip, "photos_all.json")).photos.map((p) => p.photo_id));
    const now = this.options.now();
    const old = this.shares.byAlbum(id);
    this.shares.put({
      token: old?.token ?? randomBytes(24).toString("base64url"), albumId: id, trip, best: settings.best,
      hidden: [...new Set(settings.hidden)].filter((h) => known.has(h)), people: settings.people,
      createdAt: old?.createdAt ?? new Date(now).toISOString(),
      expiresAt: expiryOf(settings, old?.expiresAt ?? null, now),
    });
    return this.share(id);
  }

  async stopSharing(id: string): Promise<void> {
    await this.album(id);
    this.shares.drop(id);
  }

  // --- UploadDesk (R4), played through in memory ---

  async limits(): Promise<UploadLimits> {
    return LIMITS;
  }

  async createUpload(files: FileSpec[], name: string | null): Promise<UploadTicket> {
    return this.simulator.createUpload(files, name);
  }

  async resign(uploadId: string, missing: number[]): Promise<Resigned> {
    return this.simulator.resign(uploadId, missing);
  }

  async completeUpload(uploadId: string, name: string | null = null): Promise<UploadComplete> {
    return this.simulator.completeUpload(uploadId, name);
  }

  // --- the recorded folder ---

  /** album id (the run id) -> trip folder, for every trip whose album.json is present. */
  async trips(): Promise<Map<string, string>> {
    const checks = await this.read<Checks>("api/checks.json").catch(() => ({}) as Checks);
    const listed = await this.read<Album[]>("api/albums.json");
    const byRun = new Map(Object.entries(checks.trips ?? {}).map(([trip, c]) => [c.run_id, trip]));
    const found = new Map<string, string>();
    for (const album of listed) {
      const trip = byRun.get(album.job_id) ?? (album.name ?? "").toLowerCase();
      if (trip && (await this.has(trip))) found.set(album.job_id, trip);
    }
    return found;
  }

  body<T>(trip: string, file: string): Promise<T> {
    return this.read<T>(`${trip}/api/${file}`);
  }

  /** Recorded albums whose trip is there, and the albums made here (newest first), deleted ones included. */
  private async everyAlbum(): Promise<Album[]> {
    const listed = await this.read<Album[]>("api/albums.json");
    const trips = await this.trips();
    const made = await Promise.all(this.simulator.madeIds().map((id) => this.anyAlbum(id)));
    return [...made, ...listed.filter((a) => trips.has(a.job_id))];
  }

  /** An album whether deleted or not (for the Deleted list and delete for good). */
  private async anyAlbum(id: string): Promise<Album> {
    if (isSimulated(id)) return this.simulator.album(id, await this.body<Album>(await this.sampleTrip(), "album.json"));
    return this.body<Album>(await this.recordedTrip(id), "album.json");
  }

  /** The trip folder an album's photos and people come from; a made album shows the sample once it is done. */
  private async trip(id: string): Promise<string> {
    if (!this.shelf.isShown(id)) throw new ApiError(404, "not_found");
    if (!isSimulated(id)) return this.recordedTrip(id);
    if ((await this.anyAlbum(id)).state !== "done") throw new ApiError(409, "not_ready");
    return this.sampleTrip();
  }

  private async recordedTrip(id: string): Promise<string> {
    const trip = (await this.trips()).get(id);
    if (!trip) throw new ApiError(404, "not_found");
    return trip;
  }

  /** The recorded trip with the fewest photos: what a tester's made album shows. */
  private async sampleTrip(): Promise<string> {
    const listed = await this.read<Album[]>("api/albums.json");
    const trips = await this.trips();
    const smallest = listed.filter((a) => trips.has(a.job_id)).sort((a, b) => a.n_photos - b.n_photos)[0];
    if (!smallest) throw new ApiError(404, "not_found");
    return trips.get(smallest.job_id)!;
  }

  private async has(trip: string): Promise<boolean> {
    return this.body(trip, "album.json").then(
      () => true,
      () => false,
    );
  }

  private async link(trip: string, rel: string | null): Promise<string | null> {
    return rel ? this.signer.sign(`${trip}/${rel}`) : null;
  }

  private read<T>(rel: string): Promise<T> {
    if (!this.cache.has(rel)) {
      const loading = readFile(path.join(this.root, rel), "utf-8").then((text) => JSON.parse(text) as T);
      loading.catch(() => this.cache.delete(rel));
      this.cache.set(rel, loading);
    }
    return this.cache.get(rel) as Promise<T>;
  }
}

/** The link's end: kept when the settings leave it out, else `expires_in_days` from now (null = never). */
function expiryOf(settings: ShareSettings, kept: string | null, now: number): string | null {
  if (settings.expires_in_days === undefined) return kept;
  return settings.expires_in_days ? new Date(now + settings.expires_in_days * 86_400_000).toISOString() : null;
}

/** The service's checks on a link's settings (422 bad_request): a Best size and an expiry it offers. */
function checkShare(settings: ShareSettings): void {
  const sizes = BEST_SIZES.filter((b): b is Exclude<Best, "all"> => b !== "all") as readonly number[];
  const days = settings.expires_in_days ?? null;
  if (!sizes.includes(settings.best) || (days !== null && !(SHARE_EXPIRY_DAYS as readonly number[]).includes(days))) {
    throw new ApiError(422, "bad_request");
  }
}
