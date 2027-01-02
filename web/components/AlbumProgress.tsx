"use client";
/** An album being made (spec-122 R5): its state in plain words on an itinerary line (Waiting, Preparing photos,
 * Choosing, Saving, Ready), the photos received and where the others went, one time estimate, and that the page can
 * be closed. Asks for the state on the poller's schedule; at Ready the page turns into the album itself. */
import { useRouter } from "next/navigation";
import { useEffect, useMemo, useState, useSyncExternalStore } from "react";

import { t } from "@/lib/copy";
import { count, minutes } from "@/lib/numbers";
import { ProgressPoller, browserTabShare } from "@/lib/poller";
import { isKnown, steps } from "@/lib/states";
import type { Album } from "@/lib/types";
import { MADE_KEY, type MadeSummary } from "@/lib/upload_run";

function usePolledAlbum(first: Album) {
  const router = useRouter();
  const [album, setAlbum] = useState(first);
  const [stuck, setStuck] = useState(false);
  useEffect(() => {
    const id = first.job_id;
    const poller = new ProgressPoller({
      read: async () => {
        const res = await fetch(`/albums/${encodeURIComponent(id)}/state`, { cache: "no-store" });
        if (!res.ok) throw new Error(`state ${res.status}`);
        return (await res.json()) as Album;
      },
      now: () => Date.now(),
      setTimer: (fn, ms) => window.setTimeout(fn, ms),
      clearTimer: (h) => window.clearTimeout(h as number),
      visible: () => document.visibilityState === "visible",
      onVisibility: (fn) => { document.addEventListener("visibilitychange", fn); return () => document.removeEventListener("visibilitychange", fn); },
      share: browserTabShare(id),
    });
    poller.start(first, (seen) => {
      setAlbum(seen.album);
      setStuck(seen.stuck);
      if (seen.album.state === "done") window.setTimeout(() => router.refresh(), 900);
    });
    return () => poller.stop();
  }, [first, router]);
  return { album, stuck };
}

const noSubscription = () => () => {};

/** The counts the upload screen left for this album (browser only; none when it was made elsewhere). */
function useSummary(id: string): MadeSummary | null {
  const raw = useSyncExternalStore(noSubscription, () => localStorage.getItem(`${MADE_KEY}${id}`), () => null);
  return useMemo(() => (raw ? (JSON.parse(raw) as MadeSummary) : null), [raw]);
}

export function AlbumProgress({ first }: { first: Album }) {
  const { album, stuck } = usePolledAlbum(first);
  const summary = useSummary(album.job_id);
  const state = isKnown(album.state) ? album.state : "queued";
  return (
    <section className="progress-view" data-state={state}>
      <p className="eyebrow">{t("progress.title", { name: album.name ?? t("albums.untitled") })}</p>
      <h2 className="display state-word" role="status" data-testid="state">{t(`states.${state}`)}</h2>
      {state === "failed" ? <Failed album={album} /> : <Itinerary state={state} />}
      {state === "done" ? (
        <p className="ready-line">{t("progress.ready")} <a className="tap solid" href={`/albums/${encodeURIComponent(album.job_id)}`}>{t("progress.open")}</a></p>
      ) : null}
      {state !== "failed" && state !== "done" ? <Facts album={album} summary={summary} stuck={stuck} /> : null}
    </section>
  );
}

function Itinerary({ state }: { state: string }) {
  return (
    <ol className="itinerary" aria-label={t("progress.line")}>
      {steps(state).map((s) => (
        <li key={s.state} className={s.mark} aria-current={s.mark === "now" ? "step" : undefined}>
          <span className="stop" aria-hidden="true" />
          <span className="label">{t(`states.${s.state}`)}</span>
        </li>
      ))}
    </ol>
  );
}

function Facts({ album, summary, stuck }: { album: Album; summary: MadeSummary | null; stuck: boolean }) {
  return (
    <div className="facts">
      <p data-testid="received">{t("progress.received", { n: album.n_photos })}</p>
      {summary ? <p className="muted">{summary.refused
        ? t("progress.counts", { chosen: count(summary.chosen), refused: count(summary.refused), sent: count(summary.sent) })
        : t("progress.countsAll", { chosen: count(summary.chosen) })}</p> : null}
      {summary?.minutes ? <p className="muted" data-testid="wait">{t("progress.estimate", { minutes: minutes(summary.minutes) })}</p> : null}
      {stuck ? <p className="warn" role="alert" data-testid="slow">{t("progress.slow")}</p> : null}
      <p className="close-note" data-testid="can-close">{t("progress.close")}</p>
    </div>
  );
}

function Failed({ album }: { album: Album }) {
  return (
    <div className="warn" role="alert">
      <p>{album.error ?? t("progress.failed")}</p>
      <p className="muted">{t("progress.failedHelp")}</p>
    </div>
  );
}
