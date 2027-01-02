"use client";
/** The album's photos by day and moment, the reason under each photo always visible (spec-122 R7; mock v7 gaps
 * G11, G12), and the photo view on top. The photo view is a layer over the grid, with its own history entry, so
 * Back, Esc or a swipe down return to the same scroll place and focus goes back to the photo that was open. */
import { useCallback, useEffect, useRef, useState } from "react";

import { PhotoView, type PhotoViewWords } from "@/components/PhotoView";
import { fill } from "@/lib/fill";
import { dayLabel, gridOrder, type Day } from "@/lib/moments";
import type { Photo } from "@/lib/types";

export interface GridWords {
  moment: string;
  alone: string;
  noDate: string;
  noDateWhy: string;
  openPhoto: string;
  view: PhotoViewWords;
}

interface Props {
  albumId: string;
  days: Day[];
  words: GridWords;
  /** spec-123: the share viewer saves through its own route (see PhotoView) */
  onSave?: (photo: Photo) => void;
}

export function MomentGrid({ albumId, days, words, onSave }: Props) {
  const order = gridOrder(days);
  const position = new Map(order.map((p, i) => [p.photo_id, i]));
  const { open, show, close, setOpen } = usePhotoLayer(order.map((p) => p.photo_id));

  return (
    <>
      {days.map((day) => (
        <section className="day" key={day.day ?? "no-date"} aria-label={day.day ? dayLabel(day.day) : words.noDate}>
          <h2 className="display">{day.day ? dayLabel(day.day) : words.noDate}</h2>
          {day.day ? null : <p className="why">{words.noDateWhy}</p>}
          <div className="day-moments">
          {day.moments.map((m) => (
            <div className="moment" key={m.key}>
              <h3>
                <span className="name">{m.scene === null ? words.alone : fill(words.moment, { n: m.scene + 1 })}</span>
                {m.time ? <span className="time">{m.time}</span> : null}
              </h3>
              <ul className="grid">
                {m.photos.map((p) => (
                  <li key={p.photo_id}>
                    <button type="button" className="tile" data-photo={p.photo_id}
                      aria-label={fill(words.openPhoto, { n: (position.get(p.photo_id) ?? 0) + 1, reason: p.reason })}
                      onClick={() => show(position.get(p.photo_id) ?? 0)}>
                      <img className="pic" src={p.display_url ?? ""} alt="" loading="lazy" decoding="async" />
                      <p className="reason">{p.reason}</p>
                    </button>
                  </li>
                ))}
              </ul>
            </div>
          ))}
          </div>
        </section>
      ))}
      {open !== null ? (
        <PhotoView albumId={albumId} photos={order} index={open} words={words.view} onIndex={setOpen} onClose={close}
          onSave={onSave} />
      ) : null}
    </>
  );
}

/** Which photo is open; opening pushes a history entry so the browser's Back closes the view. */
function usePhotoLayer(ids: string[]) {
  const [open, setOpen] = useState<number | null>(null);
  const opener = useRef<string | null>(null);

  useEffect(() => {
    const onPop = () => setOpen(null);
    window.addEventListener("popstate", onPop);
    return () => window.removeEventListener("popstate", onPop);
  }, []);

  useEffect(() => {
    document.body.style.overflow = open === null ? "" : "hidden";
    if (open === null && opener.current) {
      document.querySelector<HTMLElement>(`[data-photo="${CSS.escape(opener.current)}"]`)?.focus({ preventScroll: true });
    }
  }, [open]);

  const show = useCallback(
    (i: number) => {
      opener.current = ids[i];
      window.history.pushState({ photo: ids[i] }, "");
      setOpen(i);
    },
    [ids],
  );

  const setIndex = useCallback(
    (i: number) => {
      opener.current = ids[i];
      setOpen(i);
    },
    [ids],
  );

  const close = useCallback(() => {
    if (window.history.state?.photo) window.history.back();
    else setOpen(null);
  }, []);

  return { open, show, close, setOpen: setIndex };
}
