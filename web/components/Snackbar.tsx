"use client";
/** The line after a delete or restore (spec-122 R11, mock v7 gap G3): what happened and how long it is kept, with
 * Undo right after a delete. Leaving it clears the address so a reload doesn't show it again. */
import { useRouter } from "next/navigation";
import { useTransition } from "react";

import { restoreAlbum } from "@/app/albums/actions";
import { Icon } from "@/components/Icon";
import { t } from "@/lib/copy";

export function Snackbar({ message, undoId }: { message: string; undoId?: string }) {
  const router = useRouter();
  const [busy, start] = useTransition();
  const undo = () => start(async () => {
    if (!undoId) return;
    const r = await restoreAlbum(undoId);
    if (r.ok) router.replace("/albums");
  });
  return (
    <div className="snackbar" role="status" data-testid="snackbar">
      <p>{message}</p>
      {undoId ? <button type="button" className="tap solid" disabled={busy} onClick={undo}>{t("albums.undo")}</button> : null}
      <button type="button" className="tap icon" aria-label={t("albums.dismiss")} onClick={() => router.replace("/albums")}>
        <Icon name="close" />
      </button>
    </div>
  );
}
