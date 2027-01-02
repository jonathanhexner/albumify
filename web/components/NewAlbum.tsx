"use client";
/** "New album" on the Albums page (spec-122 R4, mock v7 gap G8): one tap opens the photo picker, or photos dropped
 * anywhere on the page start an album; the files go to the upload screen, which checks and sends them. */
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { Icon } from "@/components/Icon";
import { PickButtonIcon } from "@/components/upload/PickButton";
import { handOff } from "@/components/upload/handoff";
import { t } from "@/lib/copy";

function hasFiles(e: DragEvent): boolean {
  return [...(e.dataTransfer?.types ?? [])].includes("Files");
}

export function NewAlbum() {
  const router = useRouter();
  const [over, setOver] = useState(false);
  const go = (files: File[]) => {
    handOff(files);
    router.push("/upload");
  };

  useEffect(() => {
    const enter = (e: DragEvent) => { if (hasFiles(e)) { e.preventDefault(); setOver(true); } };
    const leave = (e: DragEvent) => { if (e.relatedTarget === null) setOver(false); };
    const drop = (e: DragEvent) => {
      if (!hasFiles(e)) return;
      e.preventDefault();
      setOver(false);
      const files = [...(e.dataTransfer?.files ?? [])];
      if (files.length) { handOff(files); router.push("/upload"); }
    };
    window.addEventListener("dragover", enter);
    window.addEventListener("dragleave", leave);
    window.addEventListener("drop", drop);
    return () => {
      window.removeEventListener("dragover", enter);
      window.removeEventListener("dragleave", leave);
      window.removeEventListener("drop", drop);
    };
  }, [router]);

  return (
    <>
      <PickButtonIcon label={t("albums.new")} onFiles={go} icon={<Icon name="plus" />} testId="new-album" />
      {over ? <div className="drop-veil" aria-hidden="true"><p className="display">{t("albums.dropHere")}</p></div> : null}
    </>
  );
}
