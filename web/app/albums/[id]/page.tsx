import type { Metadata } from "next";
import Link from "next/link";

import { AlbumFrame } from "@/components/AlbumFrame";
import { AlbumMenu } from "@/components/AlbumMenu";
import { AlbumProgress } from "@/components/AlbumProgress";
import { FaceStrip } from "@/components/FaceStrip";
import { Icon } from "@/components/Icon";
import { MomentGrid } from "@/components/MomentGrid";
import { SaveAll } from "@/components/SaveAll";
import { t } from "@/lib/copy";
import { orNotFound } from "@/lib/load";
import { SERVICE_LIMITS } from "@/lib/limits";
import { groupMoments } from "@/lib/moments";
import { restoreDate } from "@/lib/numbers";
import { serverFeed } from "@/lib/server_feed";
import { isFinal } from "@/lib/states";
import { parseBest, type Album } from "@/lib/types";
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

function menu(album: Album) {
  return (
    <AlbumMenu albumId={album.job_id} name={album.name ?? t("albums.untitled")} ready={isFinal(album.state)}
      days={SERVICE_LIMITS.restore_days} until={restoreDate(SERVICE_LIMITS.restore_days)} />
  );
}

export default async function AlbumPage({ params, searchParams }: Props) {
  const { id } = await params;
  const feed = serverFeed();
  const album = await orNotFound(feed.album(id));
  if (album.state !== "done") {
    // R5: while it is being made (or if it failed) the album's page is its progress
    return (
      <AlbumFrame album={album} section="photos" sections={false} actions={menu(album)}>
        <AlbumProgress first={album} />
      </AlbumFrame>
    );
  }
  const best = parseBest((await searchParams).best);
  const [page, people] = await Promise.all([orNotFound(feed.photos(id, best)), orNotFound(feed.people(id))]);
  const shown = page.photos.length;
  const label = best === "all" ? t("album.saveAll", { n: shown }) : t("album.saveBest", { n: best });
  const save = (
    <SaveAll albumId={id} photoIds={page.photos.map((p) => p.photo_id)} label={label}
      progress={t("album.saving", { done: "{done}", n: "{n}" })} />
  );
  // spec-123: Share opens the share page for the size on screen (Create link and copy is the second tap)
  const share = (
    <Link className="tap" href={`/albums/${id}/share?best=${best === "all" ? 30 : best}`} aria-label={t("share.actionLong")}
      data-testid="share">
      <Icon name="share" />
      <span className="save-label-long">{t("share.action")}</span>
    </Link>
  );
  return (
    <AlbumFrame album={album} section="photos" best={best} actions={<>{share}{save}{menu(album)}</>}>
      <p className="summary">
        {t("album.summary", { shown, total: page.n_photos })}
      </p>
      {page.short ? <p className="note">{t("album.short", { n: page.n_picks })}</p> : null}
      <FaceStrip albumId={id} people={people.filter((p) => !p.small)} />
      <MomentGrid albumId={id} days={groupMoments(page.photos)} words={gridWords()} />
    </AlbumFrame>
  );
}
