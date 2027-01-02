"use client";
/** Deleted albums on the Albums page (spec-122 R6, R11): each says until when it can be restored, with Restore
 * and Delete for good (which asks for the name). They still count toward this month. */
import { useRouter } from "next/navigation";
import { useState, useTransition } from "react";

import { restoreAlbum } from "@/app/albums/actions";
import { DeleteDialog } from "@/components/DeleteDialog";
import { Icon } from "@/components/Icon";
import { t } from "@/lib/copy";

export interface ShelfItem {
  id: string;
  name: string;
  until: string;
}

export function DeletedShelf({ items, days }: { items: ShelfItem[]; days: number }) {
  if (!items.length) return null;
  return (
    <section className="shelf" aria-labelledby="deleted-title" data-testid="deleted">
      <h2 id="deleted-title" className="display">{t("albums.deletedTitle")}</h2>
      <p className="muted">{t("albums.deletedIntro")}</p>
      <ul>
        {items.map((item) => <Row key={item.id} item={item} days={days} />)}
      </ul>
    </section>
  );
}

function Row({ item, days }: { item: ShelfItem; days: number }) {
  const router = useRouter();
  const [busy, start] = useTransition();
  const [error, setError] = useState<string | null>(null);
  const [forever, setForever] = useState(false);
  const restore = () => start(async () => {
    const r = await restoreAlbum(item.id);
    if (r.ok) router.replace(`/albums?restored=${encodeURIComponent(item.name)}`);
    else setError(r.error ?? null);
  });
  return (
    <li className="shelf-row" data-album={item.id}>
      <div>
        <p className="shelf-name display">{item.name}</p>
        <p className="stamp">{t("albums.deletedUntil", { date: item.until })}</p>
        {error ? <p className="warn" role="alert">{error}</p> : null}
      </div>
      <div className="actions">
        <button type="button" className="tap solid" disabled={busy} onClick={restore} aria-label={t("albums.restoreName", { name: item.name })}>
          <Icon name="restore" />{t("albums.restore")}
        </button>
        <button type="button" className="tap outline" onClick={() => setForever(true)} aria-label={t("albums.deleteForGoodName", { name: item.name })}>
          {t("albums.deleteForGood")}
        </button>
      </div>
      <DeleteDialog albumId={item.id} name={item.name} days={days} until={item.until} forever open={forever} onClose={() => setForever(false)} />
    </li>
  );
}
