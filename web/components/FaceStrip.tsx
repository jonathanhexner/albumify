/** "In this album": the people's faces at the top of the album (mock v7 gap G7), so one person is 2 taps from
 * the albums list on phone and desktop (Google Photos: 3 on a phone, 2 on a desktop). */
import Link from "next/link";

import { t } from "@/lib/copy";
import type { Person } from "@/lib/types";

const SHOWN = 8;

export function FaceStrip({ albumId, people }: { albumId: string; people: Person[] }) {
  if (people.length === 0) return null;
  return (
    <section className="faces" aria-label={t("album.inAlbum")}>
      <h2>{t("album.inAlbum")}</h2>
      {people.slice(0, SHOWN).map((p) => (
        <Link key={p.person_id} className="face-link" href={`/albums/${albumId}/people/${p.person_id}`}
          aria-label={p.name ?? t("people.photos", { n: p.image_count })}>
          {p.crop_url ? <img src={p.crop_url} alt="" /> : <span className="face-fallback" />}
        </Link>
      ))}
      <Link className="tap" href={`/albums/${albumId}/people`}>
        {t("album.allPeople")}
      </Link>
    </section>
  );
}
