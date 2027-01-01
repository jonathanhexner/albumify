"use client";
/** "Save Best N" (spec-122 R8, mock v7 gap G2): one tap saves every shown photo, one file each (as phones expect).
 * Each file comes from the same save link as "Save photo" (the copy without location). */
import { useState } from "react";

import { Icon } from "@/components/Icon";

interface Props {
  albumId: string;
  photoIds: string[];
  label: string;
  progress: string;
}

const GAP_MS = 350;

export function SaveAll({ albumId, photoIds, label, progress }: Props) {
  const [done, setDone] = useState<number | null>(null);

  async function saveAll() {
    for (const [i, id] of photoIds.entries()) {
      setDone(i);
      const a = document.createElement("a");
      a.href = `/albums/${albumId}/save/${encodeURIComponent(id)}`;
      a.download = `${id}.jpg`;
      a.click();
      await new Promise((resolve) => setTimeout(resolve, GAP_MS));
    }
    setDone(null);
  }

  const busy = done !== null;
  const text = busy ? progress.replace("{done}", String(done + 1)).replace("{n}", String(photoIds.length)) : label;
  return (
    <button type="button" className="tap" onClick={saveAll} disabled={busy} aria-label={text}>
      <Icon name="save" />
      <span className="save-label-long">{text}</span>
    </button>
  );
}
