"use client";
/** The owner's share link (spec-123 R10). No link yet: "Create link and copy" makes it and copies it in one tap
 * (Share + this = 2 taps from the album; Google Photos' "share album link" takes 3). With a link: the link, Copy,
 * Send (the phone's share sheet), what it shows (size, expiry, people), tap a photo to hide it, and Turn off, which
 * asks once. Every change is saved at once and keeps the same link. */
import { useRouter } from "next/navigation";
import { useRef, useState, useSyncExternalStore, useTransition } from "react";

import { saveShare, stopShare, type ShareResult } from "@/app/albums/[id]/share/actions";
import { Icon } from "@/components/Icon";
import { fill } from "@/lib/fill";
import { formatDay } from "@/lib/numbers";
import { BEST_SIZES, SHARE_EXPIRY_DAYS, type Photo, type ShareLink, type ShareSettings } from "@/lib/types";

export interface ShareWords {
  lede: string; ledeOn: string; create: string; copy: string; copied: string; copyFailed: string; send: string;
  linkLabel: string; on: string; shows: string; never: string; endsOn: string; settings: string; size: string;
  expiry: string; expiryNever: string; people: string; peopleHint: string; hideTitle: string; hideHint: string;
  hide: string; hidden: string; stop: string; stopTitle: string; stopBody: string; stopConfirm: string;
  stopCancel: string; stopped: string; saving: string; hiddenOne: string; hiddenMany: string;
  days: Record<number, string>;
}

interface Props {
  albumId: string;
  link: ShareLink;
  best: number;
  photos: Photo[];
  words: ShareWords;
}

const SIZES = BEST_SIZES.filter((b): b is Exclude<(typeof BEST_SIZES)[number], "all"> => b !== "all");
const KEEP = "keep";

export function shareUrl(origin: string, token: string): string {
  return `${origin}/s#${token}`;
}

const noChange = () => () => undefined;

/** Read once in the browser (nothing to subscribe to); "" / false while rendered on the server. */
function useOrigin(): string {
  return useSyncExternalStore(noChange, () => window.location.origin, () => "");
}

function useCanSend(): boolean {
  return useSyncExternalStore(noChange, () => typeof navigator.share === "function", () => false);
}

async function copyText(text: string): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch (error) {
    console.warn("share: copy refused", { error: String(error) });
    return false;
  }
}

export function SharePanel({ albumId, link: first, best, photos, words }: Props) {
  const router = useRouter();
  const origin = useOrigin();
  const [link, setLink] = useState(first);
  const [hidden, setHidden] = useState<string[]>(first.hidden);
  const [people, setPeople] = useState(first.people);
  const [expiry, setExpiry] = useState<number | null | typeof KEEP>(first.expires_at ? KEEP : null);
  const [status, setStatus] = useState("");
  const [pending, start] = useTransition();
  const url = link.token && origin ? shareUrl(origin, link.token) : "";

  // a kept end is left out of the settings, so the service keeps it as it is
  const settings = (change: Partial<ShareSettings>): ShareSettings => ({
    best, people, hidden, ...(expiry === KEEP ? {} : { expires_in_days: expiry }), ...change,
  });

  const apply = (change: Partial<ShareSettings>, after?: (r: ShareResult) => void) => start(async () => {
    const result = await saveShare(albumId, settings(change));
    if (!result.ok || !result.link) return setStatus(result.error ?? "");
    setLink(result.link);
    after?.(result);
    if (change.best !== undefined && change.best !== best) router.replace(`/albums/${albumId}/share?best=${change.best}`);
  });

  const copy = async (text: string) => setStatus((await copyText(text)) ? words.copied : words.copyFailed);

  const create = () => apply({}, (r) => {
    if (r.link?.token) void copy(shareUrl(window.location.origin, r.link.token));
  });

  const onBest = (size: number) => (link.active ? apply({ best: size }) : router.replace(`/albums/${albumId}/share?best=${size}`));
  const toggle = (id: string) => {
    const next = hidden.includes(id) ? hidden.filter((h) => h !== id) : [...hidden, id];
    setHidden(next);
    if (link.active) apply({ hidden: next });
  };

  return (
    <div className="share-panel" data-testid="share-panel" aria-busy={pending}>
      <p className="lede">{fill(link.active ? words.ledeOn : words.lede, { n: photos.length - hiddenShown(photos, hidden) })}</p>
      {link.active ? (
        <LinkBox url={url} link={link} words={words} hiddenCount={hiddenShown(photos, hidden)} onCopy={() => copy(url)} />
      ) : (
        <button type="button" className="tap solid big" disabled={pending} onClick={create} data-testid="share-create">
          <Icon name="link" />{pending ? words.saving : words.create}
        </button>
      )}
      <p className="status" role="status" data-testid="share-status">{status}</p>
      <Settings best={best} expiry={expiry} people={people} link={link} words={words} disabled={pending}
        onBest={onBest}
        onExpiry={(days) => { setExpiry(days); if (link.active) apply({ expires_in_days: days }); }}
        onPeople={(on) => { setPeople(on); if (link.active) apply({ people: on }); }} />
      <HideGrid photos={photos} hidden={hidden} words={words} onToggle={toggle} />
      {link.active ? (
        <StopLink words={words} onStop={() => start(async () => {
          const r = await stopShare(albumId);
          setStatus(r.ok ? words.stopped : r.error ?? "");
          if (r.ok) setLink({ ...link, active: false, token: null, expires_at: null, created_at: null });
        })} />
      ) : null}
    </div>
  );
}

function hiddenShown(photos: Photo[], hidden: string[]): number {
  return photos.filter((p) => hidden.includes(p.photo_id)).length;
}

interface LinkBoxProps {
  url: string;
  link: ShareLink;
  words: ShareWords;
  hiddenCount: number;
  onCopy: () => void;
}

function LinkBox({ url, link, words, hiddenCount, onCopy }: LinkBoxProps) {
  const canSend = useCanSend();
  const ends = link.expires_at ? fill(words.endsOn, { date: formatDay(link.expires_at) }) : words.never;
  const hiddenLine = hiddenCount ? ` · ${fill(hiddenCount === 1 ? words.hiddenOne : words.hiddenMany, { n: hiddenCount })}` : "";
  return (
    <div className="link-box">
      <p className="on"><strong>{words.on}</strong> · {fill(words.shows, { n: link.best })}{hiddenLine} · {ends}</p>
      <label className="field">
        <span>{words.linkLabel}</span>
        <input readOnly value={url} onFocus={(e) => e.currentTarget.select()} data-testid="share-url" />
      </label>
      <div className="actions">
        <button type="button" className="tap solid" onClick={onCopy} data-testid="share-copy"><Icon name="link" />{words.copy}</button>
        {canSend ? (
          <button type="button" className="tap outline" onClick={() => navigator.share({ url }).catch(() => undefined)}>
            <Icon name="share" />{words.send}
          </button>
        ) : null}
      </div>
    </div>
  );
}

interface SettingsProps {
  best: number;
  expiry: number | null | typeof KEEP;
  people: boolean;
  link: ShareLink;
  words: ShareWords;
  disabled: boolean;
  onBest: (size: number) => void;
  onExpiry: (days: number | null) => void;
  onPeople: (on: boolean) => void;
}

function Settings({ best, expiry, people, link, words, disabled, onBest, onExpiry, onPeople }: SettingsProps) {
  return (
    <fieldset className="share-settings" disabled={disabled}>
      <legend>{words.settings}</legend>
      <div className="best" role="group" aria-label={words.size}>
        <span className="label">{words.size}</span>
        {SIZES.map((size) => (
          <button key={size} type="button" aria-pressed={size === best} onClick={() => onBest(size)}>{size}</button>
        ))}
      </div>
      <label className="field">
        <span>{words.expiry}</span>
        <select value={String(expiry)} data-testid="share-expiry"
          onChange={(e) => onExpiry(e.target.value === "null" ? null : Number(e.target.value))}>
          {expiry === KEEP && link.expires_at ? <option value={KEEP}>{fill(words.endsOn, { date: formatDay(link.expires_at) })}</option> : null}
          <option value="null">{words.expiryNever}</option>
          {SHARE_EXPIRY_DAYS.map((d) => <option key={d} value={d}>{words.days[d]}</option>)}
        </select>
      </label>
      <label className="check">
        <input type="checkbox" checked={people} onChange={(e) => onPeople(e.target.checked)} data-testid="share-people" />
        <span>{words.people}<small>{words.peopleHint}</small></span>
      </label>
    </fieldset>
  );
}

function HideGrid({ photos, hidden, words, onToggle }: { photos: Photo[]; hidden: string[]; words: ShareWords; onToggle: (id: string) => void }) {
  return (
    <section className="share-photos" aria-label={words.hideTitle}>
      <h2>{words.hideTitle}</h2>
      <p className="hint">{words.hideHint}</p>
      <ul className="grid">
        {photos.map((p, i) => {
          const off = hidden.includes(p.photo_id);
          return (
            <li key={p.photo_id}>
              <button type="button" className={off ? "tile hidden-tile" : "tile"} aria-pressed={off} data-photo={p.photo_id}
                aria-label={fill(words.hide, { n: i + 1 })} onClick={() => onToggle(p.photo_id)}>
                <img className="pic" src={p.display_url ?? ""} alt="" loading="lazy" decoding="async" />
                {off ? <span className="hidden-label">{words.hidden}</span> : null}
              </button>
            </li>
          );
        })}
      </ul>
    </section>
  );
}

function StopLink({ words, onStop }: { words: ShareWords; onStop: () => void }) {
  const ref = useRef<HTMLDialogElement>(null);
  return (
    <>
      <button type="button" className="tap outline stop" onClick={() => ref.current?.showModal()} data-testid="share-stop">
        {words.stop}
      </button>
      <dialog ref={ref} className="sheet" aria-labelledby="stop-title" data-testid="stop-dialog">
        <h2 id="stop-title" className="display">{words.stopTitle}</h2>
        <p>{words.stopBody}</p>
        <div className="actions">
          <button type="button" className="tap danger" onClick={() => { ref.current?.close(); onStop(); }}>{words.stopConfirm}</button>
          <button type="button" className="tap outline" onClick={() => ref.current?.close()}>{words.stopCancel}</button>
        </div>
      </dialog>
    </>
  );
}
