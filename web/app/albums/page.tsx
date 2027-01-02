import Link from "next/link";

import { TesterRibbon } from "@/components/TesterRibbon";
import { t } from "@/lib/copy";
import { serverFeed } from "@/lib/server_feed";
import type { Album, Photo } from "@/lib/types";

export const dynamic = "force-dynamic";
export const metadata = { title: t("albums.title") };

interface Card {
  album: Album;
  cover: Photo[];
}

async function cards(): Promise<Card[]> {
  const feed = serverFeed();
  const albums = await feed.albums();
  return Promise.all(
    albums.map(async (album) => ({
      album,
      cover: album.state === "done" ? (await feed.photos(album.job_id, 5)).photos.slice(0, 3) : [],
    })),
  );
}

export default async function AlbumsPage() {
  const list = await cards();
  return (
    <>
      <TesterRibbon />
      <main className="page">
        <h1 className="display">{t("albums.title")}</h1>
        {list.length === 0 ? <p className="muted">{t("albums.empty")}</p> : null}
        <ul className="cards">
          {list.map(({ album, cover }, i) => (
            <li key={album.job_id} style={{ animationDelay: `${i * 80}ms` }} className="card">
              <AlbumCard album={album} cover={cover} />
            </li>
          ))}
        </ul>
      </main>
    </>
  );
}

function AlbumCard({ album, cover }: Card) {
  const name = album.name ?? t("albums.untitled");
  return (
    <Link href={`/albums/${album.job_id}`} aria-label={t("albums.open", { name })} style={{ display: "block", textDecoration: "none" }}>
      <div className="cover">
        {cover.map((p) => (p.display_url ? <img key={p.photo_id} src={p.display_url} alt="" /> : null))}
      </div>
      <div className="body">
        <h2 className="display">{name}</h2>
        <p className="muted">
          {t("albums.picked", { n: album.n_picks })} {t("albums.from", { n: album.n_photos })}
        </p>
        <span className="state">{t(`states.${album.state}`)}</span>
      </div>
    </Link>
  );
}
