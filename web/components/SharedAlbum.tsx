"use client";
/** The share link's viewer (spec-123 R11): signed out, on any phone or computer. The token is read from after the
 * `#` (never sent to a server in a URL) and posted to this site's own `/s/open`; the album shows as in the owner's
 * grid (days, moments, the photo view with swipe and keys) with Save photo through `/s/save`. An ended link shows
 * one line and nothing else. Photo links are fetched again before they expire. */
import { useCallback, useEffect, useState } from "react";

import { MomentGrid, type GridWords } from "@/components/MomentGrid";
import { fill } from "@/lib/fill";
import { groupMoments } from "@/lib/moments";
import type { Photo, SharedAlbum as Shared } from "@/lib/types";

export interface ViewerWords {
  eyebrow: string;
  summaryOne: string;
  summaryMany: string;
  note: string;
  people: string;
  loading: string;
  off: string;
  offHint: string;
  busy: string;
  failed: string;
  retry: string;
  grid: GridWords;
}

type Waiting = "loading" | "off" | "busy" | "failed";
type State = { kind: Waiting } | { kind: "ready"; album: Shared };

const EARLY_MS = 2 * 60_000;     // fetch the photo links again this long before they expire

async function post(route: string, body: object): Promise<Response> {
  return fetch(route, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body), cache: "no-store",
  });
}

function stateOf(status: number): Waiting {
  if (status === 404) return "off";
  return status === 429 ? "busy" : "failed";
}

async function load(token: string): Promise<State> {
  if (!token) return { kind: "off" };
  try {
    const r = await post("/s/open", { token });
    return r.ok ? { kind: "ready", album: (await r.json()) as Shared } : { kind: stateOf(r.status) };
  } catch (error) {
    console.warn("shared album did not open", { error: String(error) });
    return { kind: "failed" };
  }
}

/** The grid's photo shape, numbered: `n<n>` stands in for an id (the link names no photo). */
export function asPhotos(album: Shared): Photo[] {
  return album.photos.map((p) => ({
    photo_id: `n${p.n}`, rank: p.n, picked: true, reason: p.reason, scene: p.scene, taken_at: p.taken_at,
    display_url: p.display_url, view_url: p.view_url,
  }));
}

/** The token after the `#`; "" when there is none or it is not valid percent-encoding (shown as an ended link). */
export function tokenOf(hash: string): string {
  try {
    return decodeURIComponent(hash.replace(/^#/, "")).trim();
  } catch {
    return "";
  }
}

function tokenNow(): string {
  return tokenOf(window.location.hash);
}

export function SharedAlbum({ words }: { words: ViewerWords }) {
  const [state, setState] = useState<State>({ kind: "loading" });
  const open = useCallback(() => {
    void load(tokenNow()).then(setState);
  }, []);

  useEffect(() => {
    open();
    window.addEventListener("hashchange", open);
    return () => window.removeEventListener("hashchange", open);
  }, [open]);

  useEffect(() => {
    if (state.kind !== "ready") return;
    const wait = Date.parse(state.album.links_expire_at) - Date.now() - EARLY_MS;
    const timer = window.setTimeout(open, Math.max(wait, 30_000));
    return () => window.clearTimeout(timer);
  }, [state, open]);

  const save = useCallback(async (photo: Photo) => {
    const r = await post("/s/save", { token: tokenNow(), n: Number(photo.photo_id.slice(1)) });
    if (r.ok) window.location.assign(((await r.json()) as { url: string }).url);
  }, []);

  if (state.kind !== "ready") return <Status state={state.kind} words={words} onRetry={open} />;
  const { album } = state;
  return (
    <div data-testid="shared-album">
      <p className="eyebrow">{words.eyebrow}</p>
      <h1 className="display">{album.name}</h1>
      <p className="summary">{fill(album.n_shown === 1 ? words.summaryOne : words.summaryMany, { n: album.n_shown })}</p>
      <p className="note">{words.note}</p>
      {album.people.length ? <People album={album} title={words.people} /> : null}
      <MomentGrid albumId="shared" days={groupMoments(asPhotos(album))} words={words.grid} onSave={save} />
    </div>
  );
}

function People({ album, title }: { album: Shared; title: string }) {
  return (
    <section className="faces shared-faces" aria-label={title} data-testid="shared-people">
      <h2>{title}</h2>
      {album.people.map((p) => (
        <figure key={p.name} className="shared-face">
          {p.crop_url ? <img src={p.crop_url} alt="" /> : <span className="face-fallback" />}
          <figcaption>{p.name}</figcaption>
        </figure>
      ))}
    </section>
  );
}

function Status({ state, words, onRetry }: { state: Waiting; words: ViewerWords; onRetry: () => void }) {
  if (state === "loading") return <p className="summary" role="status">{words.loading}</p>;
  if (state === "off") {
    return (
      <div className="link-off" data-testid="link-off" role="status">
        <h1 className="display">{words.off}</h1>
        <p>{words.offHint}</p>
      </div>
    );
  }
  return (
    <div className="warn" role="alert" data-testid="shared-failed">
      <p>{state === "busy" ? words.busy : words.failed}</p>
      <button type="button" className="tap outline" onClick={onRetry}>{words.retry}</button>
    </div>
  );
}
