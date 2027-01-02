"use client";
/** The album's menu in its header (spec-122 R11): Delete album, or why it can't be deleted yet. */
import { useState } from "react";

import { DeleteDialog } from "@/components/DeleteDialog";
import { Icon } from "@/components/Icon";
import { t } from "@/lib/copy";

interface Props {
  albumId: string;
  name: string;
  ready: boolean;
  days: number;
  until: string;
}

export function AlbumMenu({ albumId, name, ready, days, until }: Props) {
  const [menu, setMenu] = useState(false);
  const [dialog, setDialog] = useState(false);
  return (
    <div className="menu-wrap">
      <button type="button" className="tap icon" aria-label={t("delete.menu")} aria-expanded={menu} aria-haspopup="menu"
        onClick={() => setMenu((m) => !m)} data-testid="album-menu">
        <Icon name="more" />
      </button>
      {menu ? (
        <div className="menu" role="menu">
          <button type="button" role="menuitem" className="tap" disabled={!ready}
            onClick={() => { setMenu(false); setDialog(true); }}>
            <Icon name="trash" />{t("delete.action")}
          </button>
          {ready ? null : <p className="menu-note">{t("delete.notYet")}</p>}
        </div>
      ) : null}
      <DeleteDialog albumId={albumId} name={name} days={days} until={until} open={dialog} onClose={() => setDialog(false)} />
    </div>
  );
}
