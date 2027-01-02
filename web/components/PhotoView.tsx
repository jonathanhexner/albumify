"use client";
/** The photo view (spec-122 R8, mock v7 gaps G1, G4, G18): full screen, the 2048 px copy; swipe or arrow keys for
 * the next photo, swipe down / Esc / Close / the browser's Back to close; why it is here and when it was taken are
 * on screen from the first tap; Save photo (and Shift+D) downloads the copy without location. A share link's viewer
 * (spec-123) saves through `onSave` instead of the owner's save route. */
import { useEffect, useRef, useState } from "react";

import { Icon } from "@/components/Icon";
import { useSwipe } from "@/components/useSwipe";
import { fill } from "@/lib/fill";
import { takenLabel } from "@/lib/moments";
import type { Photo } from "@/lib/types";

export interface PhotoViewWords {
  close: string;
  previous: string;
  next: string;
  counter: string;
  save: string;
  info: string;
  why: string;
  whyOut: string;
  noDate: string;
  moment: string;
  hint: string;
}

interface Props {
  albumId: string;
  photos: Photo[];
  index: number;
  words: PhotoViewWords;
  onIndex: (i: number) => void;
  onClose: () => void;
  /** spec-123: save this way (the share viewer) instead of the owner's `/albums/<id>/save/<photo>` link */
  onSave?: (photo: Photo) => void;
}

export function PhotoView({ albumId, photos, index, words, onIndex, onClose, onSave }: Props) {
  const photo = photos[index];
  const save = useRef<HTMLAnchorElement & HTMLButtonElement>(null);
  const dialog = useRef<HTMLDivElement>(null);
  const [chrome, setChrome] = useState(true);
  const [details, setDetails] = useState(true);
  const go = (step: number) => onIndex(Math.min(photos.length - 1, Math.max(0, index + step)));
  const { offset, handlers } = useSwipe({
    onLeft: () => go(1),
    onRight: () => go(-1),
    onDown: onClose,
    onTap: () => setChrome((c) => !c),
  });

  useKeys({ go, onClose, toggleDetails: () => setDetails((d) => !d), save: () => save.current?.click() });
  useEffect(() => dialog.current?.focus(), []);
  usePreload(photos, index);

  return (
    <div ref={dialog} className={chrome ? "viewer" : "viewer chrome-off"} role="dialog" aria-modal="true"
      aria-label={fill(words.counter, { i: index + 1, n: photos.length })} tabIndex={-1}>
      <div className="bar">
        <button type="button" className="tap icon" onClick={onClose} aria-label={words.close}>
          <Icon name="close" />
        </button>
        <span className="count" aria-live="polite">{fill(words.counter, { i: index + 1, n: photos.length })}</span>
        <button type="button" className="tap icon" onClick={() => setDetails((d) => !d)} aria-label={words.info}
          aria-pressed={details}>
          <Icon name="info" />
        </button>
        {onSave ? (
          <button ref={save} type="button" className="tap solid" onClick={() => onSave(photo)} aria-label={words.save}>
            <Icon name="save" />
            <span className="save-long">{words.save}</span>
          </button>
        ) : (
          <a ref={save} className="tap solid" href={`/albums/${albumId}/save/${encodeURIComponent(photo.photo_id)}`}
            download={`${photo.photo_id}.jpg`} aria-label={words.save}>
            <Icon name="save" />
            <span className="save-long">{words.save}</span>
          </a>
        )}
      </div>
      <div className="stage" {...handlers}>
        <img
          key={photo.photo_id}
          className={offset.x || offset.y ? "" : "settle"}
          src={photo.view_url ?? photo.display_url ?? ""}
          alt={photo.reason}
          draggable={false}
          style={{ transform: `translate(${offset.x}px, ${offset.y}px)`, opacity: 1 - Math.min(offset.y / 400, 0.5) }}
        />
        <button type="button" className="nav prev" onClick={() => go(-1)} aria-label={words.previous}
          disabled={index === 0}>
          <Icon name="back" />
        </button>
        <button type="button" className="nav next" onClick={() => go(1)} aria-label={words.next}
          disabled={index === photos.length - 1}>
          <Icon name="next" />
        </button>
      </div>
      {details ? <Caption photo={photo} words={words} /> : null}
    </div>
  );
}

/** Why the photo is here (or was left out) and when it was taken, on screen from the first tap (T3). */
function Caption({ photo, words }: { photo: Photo; words: PhotoViewWords }) {
  const taken = takenLabel(photo.taken_at) ?? words.noDate;
  const moment = photo.scene === null ? null : fill(words.moment, { n: photo.scene + 1 });
  return (
    <div className="caption">
      <p className="label">{photo.picked ? words.why : words.whyOut}</p>
      <p className="why display" data-testid="why">{photo.reason}</p>
      <p className="when" data-testid="when">{moment ? `${taken} · ${moment}` : taken}</p>
      <p className="hint">{words.hint}</p>
    </div>
  );
}

interface Keys {
  go: (step: number) => void;
  onClose: () => void;
  toggleDetails: () => void;
  save: () => void;
}

function keyAction(e: KeyboardEvent, keys: Keys): (() => void) | null {
  if (e.key === "ArrowRight") return () => keys.go(1);
  if (e.key === "ArrowLeft") return () => keys.go(-1);
  if (e.key === "Escape") return keys.onClose;
  if (e.key === "i" || e.key === "I") return keys.toggleDetails;
  if (e.shiftKey && (e.key === "D" || e.key === "d")) return keys.save;
  return null;
}

function useKeys(keys: Keys) {
  const latest = useRef(keys);
  useEffect(() => {
    latest.current = keys;
  });
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const action = keyAction(e, latest.current);
      if (!action) return;
      e.preventDefault();
      action();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);
}

/** The neighbours' big copies load in the background so a swipe shows the next photo at once. */
function usePreload(photos: Photo[], index: number) {
  useEffect(() => {
    for (const p of [photos[index + 1], photos[index - 1]]) {
      if (p?.view_url) new Image().src = p.view_url;
    }
  }, [photos, index]);
}
