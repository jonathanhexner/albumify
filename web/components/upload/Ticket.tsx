"use client";
/** The upload "ticket": how many photos go and their size, the cost line, the trip name, the photos going, and every
 * file that can't be used with its reason (spec-122 R4). Names and sizes are listed; no previews (HEIC can't show). */
import { t } from "@/lib/copy";
import { costLine, count, formatDay, minutes, size } from "@/lib/numbers";
import type { Checked, PickedFile, Refusal } from "@/lib/uploader";
import type { RunView } from "@/lib/upload_run";
import type { UploadLimits, Usage } from "@/lib/types";

interface Props {
  view: RunView;
  limits: UploadLimits;
  usage: Usage | null;
  rename: (name: string) => void;
  retry: () => void;
  cancel: () => void;
  startOver: () => void;
}

/** How many photos go and their size: from the check, or from the saved upload when it resumed after a reload. */
function totals(view: RunView): { n: number; bytes: number } {
  if (view.checked) return { n: view.checked.accepted.length, bytes: view.checked.bytes };
  const files = view.session?.data.files ?? [];
  return { n: files.length, bytes: files.reduce((sum, f) => sum + f.size, 0) };
}

export function Ticket({ view, limits, usage, rename, retry, cancel, startOver }: Props) {
  const checked = view.checked;
  const { n, bytes } = totals(view);
  return (
    <section className="ticket" data-testid="ticket" data-phase={view.phase}>
      <header className="ticket-head">
        <h2 className="display">{t("upload.ready", { n })}</h2>
        <span className="muted">{t("upload.size", { size: size(bytes) })}</span>
      </header>
      {checked?.blocker ? <Blocked checked={checked} limits={limits} usage={usage} startOver={startOver} /> : (
        <>
          {usage ? <p className="cost" data-testid="cost">{costLine(n, usage)}</p> : null}
          <p className="muted small">{t("upload.costLater")}</p>
          <label className="field">
            <span>{t("upload.tripName")}</span>
            <input value={view.name} onChange={(e) => rename(e.target.value)} maxLength={80} disabled={view.phase === "finishing"} />
            <span className="muted small">{t("upload.tripNameHint")}</span>
          </label>
          <Sending view={view} retry={retry} cancel={cancel} />
        </>
      )}
      {checked ? <Refused refused={checked.refused} limits={limits} /> : null}
      {checked ? <Files checked={checked} /> : null}
    </section>
  );
}

function Sending({ view, retry, cancel }: { view: RunView; retry: () => void; cancel: () => void }) {
  const finishing = view.phase === "finishing";
  return (
    <div className="sending">
      <SendBar view={view} />
      <Estimate view={view} />
      {view.phase === "paused" ? (
        <div className="warn" role="alert">
          <p>{t("upload.paused", { n: view.failed })} {t("upload.pausedWhy")}</p>
          <button type="button" className="tap solid" onClick={retry}>{t("upload.retry")}</button>
        </div>
      ) : <p className="muted small keep-on">{t("upload.keepOn")}</p>}
      {finishing ? null : <button type="button" className="tap outline" onClick={cancel}>{t("upload.cancel")}</button>}
    </div>
  );
}

function SendBar({ view }: { view: RunView }) {
  const p = view.progress ?? { sent: 0, total: view.checked?.accepted.length ?? 0, bytesSent: 0, bytesTotal: 0 };
  const { sent, total, bytesSent: done, bytesTotal: all } = p;
  const pct = all ? Math.round((done / all) * 100) : 0;
  const line = view.phase === "finishing" ? t("upload.finishing") : t("upload.sending", { sent: count(sent), total: count(total) });
  return (
    <>
      <div className="bar" role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={pct} aria-label={line}>
        <span style={{ width: `${pct}%` }} />
      </div>
      <p className="sending-line" data-testid="sending">
        {line}
        {all ? <span className="muted"> · {t("upload.sendingBytes", { sent: size(done), total: size(all) })}</span> : null}
      </p>
    </>
  );
}

/** The one time estimate (R12): the service's wait for sending and for making the album. */
function Estimate({ view }: { view: RunView }) {
  const e = view.estimate;
  if (!e) return null;
  return <p className="muted small" data-testid="estimate">{t("upload.estimate", { upload: minutes(e.upload_minutes), making: minutes(e.processing_minutes) })}</p>;
}

function Blocked({ checked, limits, usage, startOver }: { checked: Checked<PickedFile>; limits: UploadLimits; usage: Usage | null; startOver: () => void }) {
  const b = checked.blocker!;
  const left = usage ? Math.max(0, usage.photos_limit - usage.photos_used) : 0;
  const words = t(`upload.blocked.${b}`, {
    n: count(checked.accepted.length), max: b === "too_many" ? count(limits.max_photos) : limits.max_total_gb,
    size: size(checked.bytes), limit: usage?.albums_limit ?? 0, left: count(left), date: usage ? formatDay(usage.resets_on) : "",
  });
  return (
    <div className="warn" role="alert" data-testid="blocked">
      <p>{words}</p>
      <button type="button" className="tap solid" onClick={startOver}>{t("upload.startOver")}</button>
    </div>
  );
}

function Refused({ refused, limits }: { refused: { file: PickedFile; reason: Refusal }[]; limits: UploadLimits }) {
  if (!refused.length) return null;
  return (
    <div className="refused" data-testid="refused">
      <h3>{t("upload.refusedTitle", { n: refused.length })}</h3>
      <ul>
        {refused.map(({ file, reason }, i) => (
          <li key={`${file.name}-${i}`}>
            <span className="fname">{file.name}</span>
            <span className="why">{t(`upload.refusal.${reason}`, { mb: limits.max_file_mb })}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

function Files({ checked }: { checked: Checked<PickedFile> }) {
  if (!checked.accepted.length) return null;
  return (
    <details className="files">
      <summary>{t("upload.list", { n: checked.accepted.length })}</summary>
      <ul>
        {checked.accepted.map(({ file }, i) => (
          <li key={`${file.name}-${i}`}><span className="fname">{file.name}</span><span className="muted">{size(file.size)}</span></li>
        ))}
      </ul>
    </details>
  );
}
