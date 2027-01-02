/** Example albums (spec-122 R13): read-only, open signed out, from their own fixed files. Sealed by construction:
 * this module reads only its own folder and imports no album feed, no signed-in client and no session (checked by
 * tests/unit/showcase.test.ts), so nothing private can be reached from an example page.
 *
 * Only the picks are shown, with their reasons; no people, no left out (people in photos not picked stay hidden).
 * Which trips become the real examples waits for the owner's pick and the agreement of the people in them
 * (spec-122 open decisions), so the public build has none and the landing page says they come soon. The private
 * tester build (`ALBUMIFY_FEED=recorded`, behind Vercel's login) shows one recorded trip as a stand-in. */
import { readFile } from "node:fs/promises";
import path from "node:path";

import { signerFromEnv, type LinkSigner } from "@/lib/signer";

/** An example's files: `<root>/<slug>/api/album.json` and `<root>/<slug>/api/photos_best_<BEST>.json`. */
export const SHOWCASE_BEST = 20;
const SLUG = /^[a-z0-9-]{1,40}$/;

export interface ShowcasePhoto {
  photo_id: string;
  reason: string;
  url: string;
}

export interface ShowcaseAlbum {
  slug: string;
  name: string;
  n_photos: number;
  n_picks: number;
  cover: string | null;
  photos: ShowcasePhoto[];
}

interface AlbumFile {
  name: string | null;
  n_photos: number;
  n_picks: number;
}

interface PhotosFile {
  photos: { photo_id: string; picked: boolean; reason: string; display_url: string | null }[];
}

export class ShowcaseSource {
  constructor(
    readonly root: string | null,
    readonly slugs: string[],
    private readonly signer: LinkSigner,
    /** true only in the private tester build: the stand-in example is a recorded trip */
    readonly standIn = false,
  ) {}

  /** Every example whose files are there; one that is missing or broken is left out (and logged). */
  async list(): Promise<ShowcaseAlbum[]> {
    const found = await Promise.all(this.slugs.map((slug) => this.album(slug).catch(() => null)));
    return found.filter((a): a is ShowcaseAlbum => a !== null);
  }

  /** One example; rejects for a slug that is not listed (so a crafted address reads nothing else). */
  async album(slug: string): Promise<ShowcaseAlbum> {
    if (!this.root || !SLUG.test(slug) || !this.slugs.includes(slug)) throw new Error(`no example ${slug}`);
    const [album, page] = await Promise.all([
      this.read<AlbumFile>(slug, "album.json"),
      this.read<PhotosFile>(slug, `photos_best_${SHOWCASE_BEST}.json`),
    ]);
    const picks = page.photos.filter((p) => p.picked && p.display_url);
    const photos = await Promise.all(
      picks.map(async (p) => ({ photo_id: p.photo_id, reason: p.reason, url: await this.signer.sign(`${slug}/${p.display_url}`) })),
    );
    return { slug, name: album.name ?? slug, n_photos: album.n_photos, n_picks: photos.length, cover: photos[0]?.url ?? null, photos };
  }

  private async read<T>(slug: string, file: string): Promise<T> {
    const text = await readFile(path.join(this.root!, slug, "api", file), "utf-8").catch((error: unknown) => {
      console.warn("showcase: example file missing", { slug, file });
      throw error;
    });
    return JSON.parse(text) as T;
  }
}

/** The public build: `ALBUMIFY_SHOWCASE_DIR` + `ALBUMIFY_SHOWCASE_TRIPS` (none set yet: no examples). The tester
 * build (`ALBUMIFY_FEED=recorded`): one recorded trip from the recorded folder, `budapest` unless named. */
export function showcaseFromEnv(env: Record<string, string | undefined> = process.env): ShowcaseSource {
  const tester = env.ALBUMIFY_FEED === "recorded";   // read here, not via lib/feed: this module imports no feed
  const named = (env.ALBUMIFY_SHOWCASE_TRIPS ?? "").split(",").map((s) => s.trim()).filter(Boolean);
  if (env.ALBUMIFY_SHOWCASE_DIR) return new ShowcaseSource(env.ALBUMIFY_SHOWCASE_DIR, named, signerFromEnv(env));
  if (!tester) return new ShowcaseSource(null, [], signerFromEnv(env));
  const root = env.ALBUMIFY_RECORDED_DIR || path.join(process.cwd(), ".tester-data");
  return new ShowcaseSource(root, named.length ? named : ["budapest"], signerFromEnv(env), true);
}
