"use client";
/** The one delete story (spec-122 R11, mock v7 gap G3): Delete moves the album to Deleted, kept `days` days with
 * Restore, and says it still counts this month. "Delete for good now" needs the album's name typed (case ignored).
 * A native modal dialog: focus stays inside, Esc closes, and it fits a 390 px screen. */
import { useEffect, useRef, useState, useTransition } from "react";

import { deleteAlbum, deleteForGood } from "@/app/albums/actions";
import { t } from "@/lib/copy";
import { nameMatches } from "@/lib/shelf";

interface Props {
  albumId: string;
  name: string;
  days: number;
  until: string;
  /** open straight in the "for good" step (from the Deleted list) */
  forever?: boolean;
  open: boolean;
  onClose: () => void;
}

export function DeleteDialog({ albumId, name, days, until, forever = false, open, onClose }: Props) {
  const ref = useRef<HTMLDialogElement>(null);
  const [step, setStep] = useState<"soft" | "forever">(forever ? "forever" : "soft");
  const [typed, setTyped] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, start] = useTransition();

  useEffect(() => {
    const d = ref.current;
    if (open && d && !d.open) d.showModal();
    if (!open && d?.open) d.close();
  }, [open]);

  const run = (action: () => Promise<{ ok: boolean; error?: string }>) =>
    start(async () => {
      const result = await action();
      if (!result.ok) setError(result.error ?? null);
    });

  return (
    <dialog ref={ref} className="sheet" onClose={onClose} aria-labelledby="delete-title" data-testid="delete-dialog">
      {step === "soft" ? (
        <>
          <h2 id="delete-title" className="display">{t("delete.title", { name })}</h2>
          <p>{t("delete.body", { days, date: until })}</p>
          <div className="actions">
            <button type="button" className="tap danger" disabled={busy} onClick={() => run(() => deleteAlbum(albumId))}>
              {busy ? t("delete.working") : t("delete.confirm")}
            </button>
            <button type="button" className="tap outline" onClick={onClose}>{t("delete.cancel")}</button>
          </div>
          <button type="button" className="tap link" onClick={() => setStep("forever")}>{t("delete.instead")}</button>
        </>
      ) : (
        <form onSubmit={(e) => { e.preventDefault(); run(() => deleteForGood(albumId, typed)); }}>
          <h2 id="delete-title" className="display">{t("delete.foreverTitle", { name })}</h2>
          <p>{t("delete.foreverBody")}</p>
          <label className="field">
            <span>{t("delete.typeName")}</span>
            <input value={typed} onChange={(e) => setTyped(e.target.value)} placeholder={t("delete.typeNameHint", { name })}
              autoComplete="off" autoCapitalize="off" spellCheck={false} data-testid="type-name" />
          </label>
          <div className="actions">
            <button type="submit" className="tap danger" disabled={busy || !nameMatches(typed, name)}>
              {busy ? t("delete.working") : t("delete.forever")}
            </button>
            <button type="button" className="tap outline" onClick={onClose}>{t("delete.cancel")}</button>
          </div>
        </form>
      )}
      {error ? <p className="warn" role="alert">{error}</p> : null}
    </dialog>
  );
}
