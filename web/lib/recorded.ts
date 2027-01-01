/** The recorded feed (spec-122 R1, decision 30): the website running on recorded albums. It answers `AlbumFeed`
 * from the exact public-API bodies in a recorded folder (D:\albumify-recorded\README.md):
 *   api/albums.json, api/me.json, api/checks.json, <trip>/api/{album,people,photos_*}.json
 * A trip listed in albums.json whose folder is not there yet is skipped. Image links in the bodies are relative to
 * the trip folder and are resolved by a `LinkSigner`. Renames are held in memory (writes are not recorded). */
import { readFile } from "node:fs/promises";
import path from "node:path";

import type { AlbumFeed } from "@/lib/feed";
import { ApiError } from "@/lib/errors";
import type { LinkSigner } from "@/lib/signer";
import type { Album, Best, Me, Person, PhotosPage } from "@/lib/types";

export const MAX_NAME = 60;

interface Checks {
  trips?: Record<string, { run_id?: string }>;
}

export class RecordedFeed implements AlbumFeed {
  private readonly cache = new Map<string, Promise<unknown>>();
  private readonly names = new Map<string, string>();

  constructor(
    readonly root: string,
    private readonly signer: LinkSigner,
  ) {}

  me(): Promise<Me> {
    return this.read<Me>("api/me.json");
  }

  async albums(): Promise<Album[]> {
    const listed = await this.read<Album[]>("api/albums.json");
    const trips = await this.trips();
    return listed.filter((a) => trips.has(a.job_id));
  }

  async album(id: string): Promise<Album> {
    return this.body<Album>(await this.trip(id), "album.json");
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

  private async trip(id: string): Promise<string> {
    const trip = (await this.trips()).get(id);
    if (!trip) throw new ApiError(404, "not_found");
    return trip;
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
