import Link from "next/link";

import { AlbumFrame } from "@/components/AlbumFrame";
import { t } from "@/lib/copy";
import { orNotFound } from "@/lib/load";
import { serverFeed } from "@/lib/server_feed";
import type { Person } from "@/lib/types";

export const dynamic = "force-dynamic";
export const metadata = { title: t("people.title") };

interface Props {
  params: Promise<{ id: string }>;
}

/** People with face pictures; "Smaller groups" listed, never hidden (spec-122 R10). */
export default async function PeoplePage({ params }: Props) {
  const { id } = await params;
  const feed = serverFeed();
  const [album, people] = await Promise.all([orNotFound(feed.album(id)), orNotFound(feed.people(id))]);
  const main = people.filter((p) => !p.small);
  const smaller = people.filter((p) => p.small);
  return (
    <AlbumFrame album={album} section="people">
      <div className="people-page">
        {people.length === 0 ? <p className="muted">{t("people.empty")}</p> : <p className="muted">{t("people.intro")}</p>}
        <PeopleList albumId={id} people={main} />
        {smaller.length ? (
          <>
            <h2 className="display">{t("people.smaller")}</h2>
            <p className="muted">{t("people.smallerWhy")}</p>
            <PeopleList albumId={id} people={smaller} />
          </>
        ) : null}
      </div>
    </AlbumFrame>
  );
}

function PeopleList({ albumId, people }: { albumId: string; people: Person[] }) {
  return (
    <ul className="people">
      {people.map((p) => (
        <li key={p.person_id}>
          <Link className="person" href={`/albums/${albumId}/people/${p.person_id}`} data-person={p.person_id}>
            {p.crop_url ? <img src={p.crop_url} alt="" /> : <span className="face-fallback" />}
            <span className={p.name ? "who" : "who unnamed"}>{p.name ?? t("people.unnamed")}</span>
            <span className="count">{t("people.photos", { n: p.image_count })}</span>
          </Link>
        </li>
      ))}
    </ul>
  );
}
