"use client";
/** The upload screen (spec-122 R4): choose or drop photos, see what can't be used and why, the cost line, and the
 * photos going; after a reload it asks for the same photos again. Sending starts once the files pass the checks
 * (nothing counts until the last photo is sent; Cancel is always there). */
import { useState, type DragEvent } from "react";

import { PickButton } from "@/components/upload/PickButton";
import { Ticket } from "@/components/upload/Ticket";
import { useUploadRun } from "@/components/upload/useUploadRun";
import { useWakeLock } from "@/components/upload/useWakeLock";
import { t } from "@/lib/copy";
import { count } from "@/lib/numbers";
import { isSending, type RunView } from "@/lib/upload_run";
import type { UploadLimits, Usage } from "@/lib/types";

interface Props {
  limits: UploadLimits;
  usage: Usage | null;
  usageText: string | null;
  /** tester build: the simulated send speed in bytes a second; null = real uploads */
  simulate: number | null;
}

export function UploadFlow({ limits, usage, usageText, simulate }: Props) {
  const { view, run } = useUploadRun(limits, usage, simulate);
  useWakeLock(isSending(view.phase));
  const choose = (files: File[]) => void run.choose(files);

  return (
    <div className="upload-flow" aria-live="polite">
      {simulate !== null ? <p className="note tester-note">{t("upload.tester")}</p> : null}
      <Stage view={view} limits={limits} usageText={usageText} choose={choose}
        rename={(n) => run.rename(n)} retry={() => void run.retry()}
        cancel={() => run.cancel()} startOver={() => run.startOver()} usage={usage} />
    </div>
  );
}

interface StageProps {
  view: RunView;
  limits: UploadLimits;
  usage: Usage | null;
  usageText: string | null;
  choose: (files: File[]) => void;
  rename: (name: string) => void;
  retry: () => void;
  cancel: () => void;
  startOver: () => void;
}

function Stage(p: StageProps) {
  const { phase } = p.view;
  if (phase === "pick") return <Picker limits={p.limits} usageText={p.usageText} choose={p.choose} />;
  if (phase === "resume") return <Resume view={p.view} choose={p.choose} startOver={p.startOver} />;
  if (phase === "cancelled" || phase === "error") return <Stopped view={p.view} startOver={p.startOver} />;
  return <Ticket view={p.view} limits={p.limits} usage={p.usage} rename={p.rename} retry={p.retry} cancel={p.cancel} startOver={p.startOver} />;
}

function Picker({ limits, usageText, choose }: { limits: UploadLimits; usageText: string | null; choose: (f: File[]) => void }) {
  const [over, setOver] = useState(false);
  const drop = (e: DragEvent) => {
    e.preventDefault();
    setOver(false);
    const files = [...e.dataTransfer.files];
    if (files.length) choose(files);
  };
  return (
    <section className={over ? "dropzone over" : "dropzone"} data-testid="dropzone"
      onDragOver={(e) => { e.preventDefault(); setOver(true); }} onDragLeave={() => setOver(false)} onDrop={drop}>
      <PickButton label={t("upload.choose")} onFiles={choose} testId="choose" />
      <p className="drop-hint">{t("upload.dropZone")}</p>
      <p className="muted small">{t("upload.limits", { max: count(limits.max_photos), mb: limits.max_file_mb })}</p>
      {usageText ? <p className="muted small">{usageText}</p> : null}
    </section>
  );
}

function Resume({ view, choose, startOver }: { view: RunView; choose: (f: File[]) => void; startOver: () => void }) {
  const s = view.session!;
  const total = s.data.files.length;
  const sent = s.sent.size;
  return (
    <section className="ticket resume" data-testid="resume">
      <h2 className="display">{t("upload.resumeTitle")}</h2>
      <p>{t("upload.resume", { sent: count(sent), total: count(total), name: s.data.name ?? t("upload.resumeUntitled"), left: count(total - sent) })}</p>
      {view.unmatched ? <p className="warn">{t("upload.resumeMissing", { n: view.unmatched })}</p> : null}
      <div className="actions">
        <PickButton label={view.unmatched ? t("upload.chooseMore") : t("upload.choose")} onFiles={choose} testId="choose" />
        <button type="button" className="tap outline" onClick={startOver}>{t("upload.startOver")}</button>
      </div>
    </section>
  );
}

function Stopped({ view, startOver }: { view: RunView; startOver: () => void }) {
  return (
    <section className="ticket stopped">
      <p>{view.phase === "cancelled" ? t("upload.cancelled") : view.error}</p>
      <button type="button" className="tap solid" onClick={startOver}>{t("upload.startOver")}</button>
    </section>
  );
}
