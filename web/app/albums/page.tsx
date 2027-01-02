/** Albums (spec-122 R6): one card per album with its state, "New album" (picker or drop), this month's usage, and
 * deleted albums under "Deleted, restorable until <date>" with Restore (R11). */
import Link from "next/link";

import { DeletedShelf, type ShelfItem } from "@/components/DeletedShelf";
import { Icon } from "@/components/Icon";
import { NewAlbum } from "@/components/NewAlbum";
import { Snackbar } from "@/components/Snackbar";
import { TesterRibbon } from "@/components/TesterRibbon";
import { t } from "@/lib/copy";
import { SERVICE_LIMITS } from "@/lib/limits";
import { formatDay, usageLine } from "@/lib/numbers";
import { serverFeed } from "@/lib/server_feed";
import type { Album, Photo } from "@/lib/types";

export const dynamic = "force-dynamic";
export const metadata = { title: t("albums.title") };

interface Card {
  album: Album;
  cover: Photo[];
}

type Search = Promise<{ deleted?: string; restored?: string; gone?: string }>;

async function cards(albums: Album[]): Promise<Card[]> {
  const feed = serverFeed();
  return Promise.all(
    albums.map(async (album) => ({
      album,
      cover: album.state === "done" ? (await feed.photos(album.job_id, 5)).photos.slice(0, 3) : [],
    })),
  );
}

function shelf(deleted: Album[]): ShelfItem[] {
  return deleted.map((a) => ({ id: a.job_id, name: a.name ?? t("albums.untitled"), until: a.restore_until ? formatDay(a.restore_until) : "" }));
}

/** The line after a delete, restore or delete for good, from the address the action sent us to. */
function notice(search: Awaited<Search>, deleted: Album[]) {
  const moved = search.deleted ? deleted.find((a) => a.job_id === search.deleted) : undefined;
  if (moved) {
    const message = t("albums.movedToDeleted", {
      name: moved.name ?? t("albums.untitled"), days: SERVICE_LIMITS.restore_days, date: moved.restore_until ? formatDay(moved.restore_until) : "",
    });
    return <Snackbar message={message} undoId={moved.job_id} />;
  }
  if (search.restored) return <Snackbar message={t("albums.restored", { name: search.restored })} />;
  if (search.gone) return <Snackbar message={t("albums.goneForGood", { name: search.gone })} />;
  return null;
}

export default async function AlbumsPage({ searchParams }: { searchParams: Search }) {
  const feed = serverFeed();
  const [albums, deleted, me, search] = await Promise.all([feed.albums(), feed.deletedAlbums(), feed.me(), searchParams]);
  const list = await cards(albums);
  return (
    <>
      <TesterRibbon />
      <main className="page">
        <div className="page-head">
          <h1 className="display">{t("albums.title")}</h1>
          <div className="head-actions">
            <NewAlbum />
            <Link className="tap icon" href="/account" aria-label={t("site.account")}><Icon name="account" /></Link>
          </div>
        </div>
        {me.usage ? <p className="usage-line muted" data-testid="usage">{usageLine(me.usage)}</p> : null}
        {list.length === 0 ? <p className="muted">{t("albums.empty")} {t("albums.newHint")}</p> : null}
        <ul className="cards">
          {list.map(({ album, cover }, i) => (
            <li key={album.job_id} style={{ animationDelay: `${i * 80}ms` }} className="card" data-album={album.job_id}>
              <AlbumCard album={album} cover={cover} />
            </li>
          ))}
        </ul>
        <DeletedShelf items={shelf(deleted)} days={SERVICE_LIMITS.restore_days} />
      </main>
      {notice(search, deleted)}
    </>
  );
}

function AlbumCard({ album, cover }: Card) {
  const name = album.name ?? t("albums.untitled");
  const done = album.state === "done";
  return (
    <Link href={`/albums/${album.job_id}`} aria-label={done ? t("albums.open", { name }) : t("albums.openProgress", { name })}
      style={{ display: "block", textDecoration: "none" }}>
      <div className={done ? "cover" : "cover making"}>
        {done
          ? cover.map((p) => (p.display_url ? <img key={p.photo_id} src={p.display_url} alt="" /> : null))
          : <span className="making-word display">{t(`states.${album.state}`)}</span>}
      </div>
      <div className="body">
        <h2 className="display">{name}</h2>
        <p className="muted">
          {done ? `${t("albums.picked", { n: album.n_picks })} ${t("albums.from", { n: album.n_photos })}` : t("progress.received", { n: album.n_photos })}
        </p>
        <span className={`state state-${album.state}`}>{t(`states.${album.state}`)}</span>
      </div>
    </Link>
  );
}
