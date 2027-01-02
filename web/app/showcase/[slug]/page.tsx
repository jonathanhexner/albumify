/** An example album (spec-122 R13): read-only, signed out, from the sealed example source (lib/showcase.ts),
 * never from the album feed. Only the picks with their reasons: no people, nothing left out. */
import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";

import { Icon } from "@/components/Icon";
import { TesterRibbon } from "@/components/TesterRibbon";
import { t } from "@/lib/copy";
import { showcaseFromEnv, type ShowcaseAlbum, type ShowcaseSource } from "@/lib/showcase";

export const dynamic = "force-dynamic";

interface Props {
  params: Promise<{ slug: string }>;
}

async function load(source: ShowcaseSource, slug: string): Promise<ShowcaseAlbum> {
  return source.album(slug).catch(() => notFound());
}

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: (await load(showcaseFromEnv(), (await params).slug)).name };
}

export default async function ShowcasePage({ params }: Props) {
  const source = showcaseFromEnv();
  const album = await load(source, (await params).slug);
  return (
    <>
      <TesterRibbon />
      <main className="page" id="main" data-testid="showcase">
        <Link className="tap back-link" href="/"><Icon name="back" />{t("site.home")}</Link>
        <p className="eyebrow">{t("showcase.eyebrow")}</p>
        <h1 className="display">{album.name}</h1>
        <p className="summary">{t("showcase.summary", { shown: album.n_picks, total: album.n_photos })}</p>
        <p className="note">{t("showcase.readOnly")}</p>
        {source.standIn ? <p className="note tester-note">{t("showcase.tester")}</p> : null}
        <ul className="grid showcase-grid">
          {album.photos.map((p) => (
            <li key={p.photo_id}>
              <figure className="tile">
                <img className="pic" src={p.url} alt={p.reason} loading="lazy" />
                <figcaption className="reason">{p.reason}</figcaption>
              </figure>
            </li>
          ))}
        </ul>
      </main>
    </>
  );
}
