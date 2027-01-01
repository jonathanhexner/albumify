import Link from "next/link";
import { notFound } from "next/navigation";

import { AlbumFrame } from "@/components/AlbumFrame";
import { Icon } from "@/components/Icon";
import { NameEditor } from "@/components/NameEditor";
import { t } from "@/lib/copy";
import { orNotFound } from "@/lib/load";
import { serverFeed } from "@/lib/server_feed";

import { renamePerson } from "./actions";

export const dynamic = "force-dynamic";

interface Props {
  params: Promise<{ id: string; pid: string }>;
}

/** One person: the face picture, the count, the name edited in place (spec-122 R10; T5 in 3 taps). */
export default async function PersonPage({ params }: Props) {
  const { id, pid } = await params;
  const feed = serverFeed();
  const [album, people] = await Promise.all([orNotFound(feed.album(id)), orNotFound(feed.people(id))]);
  const person = people.find((p) => p.person_id === pid);
  if (!person) notFound();
  return (
    <AlbumFrame album={album} section="people">
      <div className="people-page">
        <Link className="tap" href={`/albums/${id}/people`}>
          <Icon name="back" />
          {t("people.back")}
        </Link>
      </div>
      <section className="profile" aria-label={person.name ?? t("people.unnamed")}>
        {person.crop_url ? <img src={person.crop_url} alt="" /> : <span className="face-fallback" />}
        <NameEditor
          albumId={id}
          personId={pid}
          name={person.name}
          action={renamePerson}
          words={{
            add: t("people.unnamed"),
            label: t("people.name"),
            save: t("people.nameSave"),
            cancel: t("people.nameCancel"),
            saved: t("people.renamed"),
          }}
        />
        <p className="muted">{t("people.photos", { n: person.image_count })}</p>
        <p className="note">{t("people.photosSoon")}</p>
      </section>
    </AlbumFrame>
  );
}
