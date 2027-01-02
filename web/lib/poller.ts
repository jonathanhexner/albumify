/** Asks for an album's state on a fixed schedule while it is being made (spec-122 R5, T3.3):
 *   every 5 s while the page is visible, every 30 s after 3 unchanged answers, paused while hidden, stopped at done or
 *   failed; after 2 hours without a change the answer is marked `stuck` ("taking longer than expected").
 * With a `TabShare`, one visible tab asks and the others listen: the asking tab holds the lead only while it is
 * visible, so a hidden tab hands the asking over. Timers, clock and visibility are injected (tested without a
 * browser). */
import { isFinal } from "@/lib/states";
import type { Album } from "@/lib/types";

export const FAST_MS = 5_000;
export const SLOW_MS = 30_000;
export const SLOW_AFTER = 3;
export const STUCK_MS = 2 * 60 * 60 * 1000;

export function nextDelay(unchanged: number): number {
  return unchanged >= SLOW_AFTER ? SLOW_MS : FAST_MS;
}

export interface Seen {
  album: Album;
  stuck: boolean;
}

export interface TabShare {
  /** Calls `onLead` once this tab may ask; the returned function gives the lead up. */
  lead(onLead: () => void): () => void;
  publish(album: Album): void;
  listen(onAlbum: (album: Album) => void): () => void;
}

export interface PollerDeps {
  read: () => Promise<Album>;
  now: () => number;
  setTimer: (fn: () => void, ms: number) => unknown;
  clearTimer: (handle: unknown) => void;
  visible: () => boolean;
  onVisibility: (fn: () => void) => () => void;
  share?: TabShare;
}

function signature(a: Album): string {
  return `${a.state}|${a.progress?.done ?? ""}|${a.n_photos}|${a.n_picks}`;
}

export class ProgressPoller {
  private timer: unknown = null;
  private unchanged = 0;
  private lastSig = "";
  private lastChange = 0;
  private leading = false;
  private giveUp: (() => void) | null = null;
  private cleanups: (() => void)[] = [];
  private stopped = false;

  constructor(private readonly deps: PollerDeps) {}

  /** `first`: the state the page was drawn with; `onSeen` gets every answer after it. */
  start(first: Album, onSeen: (seen: Seen) => void): void {
    this.onSeen = onSeen;
    this.note(first);
    if (isFinal(first.state)) return;
    this.cleanups.push(this.deps.onVisibility(() => this.visibilityChanged()));
    if (this.deps.share) this.cleanups.push(this.deps.share.listen((a) => this.heard(a)));
    this.visibilityChanged();
  }

  stop(): void {
    this.stopped = true;
    this.quiet();
    this.cleanups.forEach((fn) => fn());
    this.cleanups = [];
  }

  private onSeen: (seen: Seen) => void = () => {};

  private visibilityChanged(): void {
    if (this.stopped) return;
    if (!this.deps.visible()) return this.quiet();
    if (this.giveUp || this.leading) return;
    if (!this.deps.share) return this.becomeLeader();
    this.giveUp = this.deps.share.lead(() => this.becomeLeader());
  }

  private becomeLeader(): void {
    if (this.stopped || !this.deps.visible()) return;   // the lock came after the tab was hidden
    this.leading = true;
    this.schedule(0);
  }

  /** Hidden (or stopped): no asking, and the lead goes to another visible tab. */
  private quiet(): void {
    if (this.timer !== null) this.deps.clearTimer(this.timer);
    this.timer = null;
    this.leading = false;
    this.giveUp?.();
    this.giveUp = null;
  }

  private schedule(ms: number): void {
    this.timer = this.deps.setTimer(() => void this.tick(), ms);
  }

  private async tick(): Promise<void> {
    this.timer = null;
    if (!this.leading || this.stopped) return;
    const album = await this.deps.read().catch(() => null);
    if (this.stopped) return;
    if (album) {
      this.deps.share?.publish(album);
      this.heard(album);
    } else {
      this.unchanged += 1;                      // no answer (offline): ask again, more slowly
    }
    if (!album || !isFinal(album.state)) this.schedule(nextDelay(this.unchanged));
  }

  private heard(album: Album): void {
    this.note(album);
    this.onSeen({ album, stuck: this.deps.now() - this.lastChange >= STUCK_MS });
    if (isFinal(album.state)) this.stop();
  }

  private note(album: Album): void {
    const sig = signature(album);
    if (sig !== this.lastSig) {
      this.lastSig = sig;
      this.lastChange = this.deps.now();
      this.unchanged = 0;
    } else {
      this.unchanged += 1;
    }
  }
}

/** The browser's TabShare: a Web Lock per album decides who asks, a BroadcastChannel carries the answers. Without
 * Web Locks every tab asks (older browsers). */
export function browserTabShare(albumId: string): TabShare | undefined {
  if (typeof BroadcastChannel === "undefined") return undefined;
  const channel = new BroadcastChannel(`albumify-progress-${albumId}`);
  const locks = (navigator as Navigator & { locks?: LockManager }).locks;
  return {
    lead(onLead) {
      if (!locks) {
        onLead();
        return () => {};
      }
      let release: () => void = () => {};
      const held = new Promise<void>((resolve) => { release = resolve; });
      void locks.request(`albumify-progress-${albumId}`, () => { onLead(); return held; });
      return () => release();
    },
    publish: (album) => channel.postMessage(album),
    listen(onAlbum) {
      const handler = (e: MessageEvent<Album>) => onAlbum(e.data);
      channel.addEventListener("message", handler);
      return () => { channel.removeEventListener("message", handler); channel.close(); };
    },
  };
}
