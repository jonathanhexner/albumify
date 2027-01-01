import type { Metadata } from "next";

import { AlbumFrame } from "@/components/AlbumFrame";
import { FaceStrip } from "@/components/FaceStrip";
import { MomentGrid } from "@/components/MomentGrid";
import { SaveAll } from "@/components/SaveAll";
import { t } from "@/lib/copy";
import { orNotFound } from "@/lib/load";
import { groupMoments } from "@/lib/moments";
import { serverFeed } from "@/lib/server_feed";
import { parseBest } from "@/lib/types";
import { gridWords } from "@/lib/view_words";

export const dynamic = "force-dynamic";

interface Props {
  params: Promise<{ id: string }>;
  searchParams: Promise<{ best?: string | string[] }>;
}

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { id } = await params;
  const album = await orNotFound(serverFeed().album(id));
  return { title: album.name ?? t("albums.untitled") };
}

export default async function AlbumPage({ params, searchParams }: Props) {
  const { id } = await params;
  const best = parseBest((await searchParams).best);
  const feed = serverFeed();
  const [album, page, people] = await Promise.all([
    orNotFound(feed.album(id)),
    orNotFound(feed.photos(id, best)),
    orNotFound(feed.people(id)),
  ]);
  const shown = page.photos.length;
  const label = best === "all" ? t("album.saveAll", { n: shown }) : t("album.saveBest", { n: best });
  const save = (
    <SaveAll albumId={id} photoIds={page.photos.map((p) => p.photo_id)} label={label}
      progress={t("album.saving", { done: "{done}", n: "{n}" })} />
  );
  return (
    <AlbumFrame album={album} section="photos" best={best} actions={save}>
      <p className="summary">
        {t("album.summary", { shown, total: page.n_photos })}
      </p>
      {page.short ? <p className="note">{t("album.short", { n: page.n_picks })}</p> : null}
      <FaceStrip albumId={id} people={people.filter((p) => !p.small)} />
      <MomentGrid albumId={id} days={groupMoments(page.photos)} words={gridWords()} />
    </AlbumFrame>
  );
}
