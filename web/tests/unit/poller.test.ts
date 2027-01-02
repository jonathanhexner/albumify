// ut_ProgressPoller + ut_States: the progress schedule (spec-122 R5, T3.3) on a fake clock: 5 s, 30 s after 3
// unchanged answers, paused while hidden, stopped at done / failed, "stuck" after 2 h without change, one tab asks.
import { describe, expect, it } from "vitest";

import { FAST_MS, ProgressPoller, SLOW_MS, STUCK_MS, nextDelay, type PollerDeps, type Seen, type TabShare } from "@/lib/poller";
import { isFinal, isKnown, steps } from "@/lib/states";
import type { Album } from "@/lib/types";

function album(state: string, done = 0): Album {
  return {
    job_id: "j", name: "Rome", status: state, state, created_at: "", n_photos: 10, n_picks: 0, error: null, style: null,
    deleted_at: null, restore_until: null, progress: { state, steps: [], done, total: 5, fraction: 0 },
  };
}

/** A clock and a timer list the test moves by hand. */
class World {
  time = 0;
  shown = true;
  timers: { at: number; fn: () => void; id: number }[] = [];
  visibility: (() => void)[] = [];
  answers: (Album | Error)[] = [];
  reads = 0;
  private next = 1;

  deps(extra: Partial<PollerDeps> = {}): PollerDeps {
    return {
      read: async () => {
        this.reads += 1;
        const a = this.answers.length > 1 ? this.answers.shift()! : this.answers[0];
        if (a instanceof Error) throw a;
        return a;
      },
      now: () => this.time,
      setTimer: (fn, ms) => { const id = this.next++; this.timers.push({ at: this.time + ms, fn, id }); return id; },
      clearTimer: (id) => { this.timers = this.timers.filter((t) => t.id !== id); },
      visible: () => this.shown,
      onVisibility: (fn) => { this.visibility.push(fn); return () => {}; },
      ...extra,
    };
  }

  /** Runs the next timer; returns the wait it had. */
  async step(): Promise<number> {
    this.timers.sort((a, b) => a.at - b.at);
    const t = this.timers.shift();
    if (!t) return -1;
    const waited = t.at - this.time;
    this.time = t.at;
    t.fn();
    await new Promise((r) => setTimeout(r, 0));
    return waited;
  }

  setVisible(v: boolean) {
    this.shown = v;
    this.visibility.forEach((fn) => fn());
  }
}

describe("ProgressPoller", () => {
  it("asks every 5 s, then every 30 s after 3 unchanged answers, and stops at done", async () => {
    const w = new World();
    w.answers = [album("running", 1), album("running", 1), album("running", 1), album("running", 1), album("running", 1), album("done")];
    const seen: Seen[] = [];
    new ProgressPoller(w.deps()).start(album("queued"), (s) => seen.push(s));
    const waits: number[] = [];
    for (let i = 0; i < 7; i += 1) waits.push(await w.step());
    // first ask at once, change (queued -> running), then 3 unchanged at 5 s, then 30 s, then done: no more timers
    expect(waits).toEqual([0, FAST_MS, FAST_MS, FAST_MS, SLOW_MS, SLOW_MS, -1]);
    expect(seen.at(-1)!.album.state).toBe("done");
    expect(w.reads).toBe(6);
  });

  it("does not ask at all for an album that is already done or failed", async () => {
    const w = new World();
    new ProgressPoller(w.deps()).start(album("failed"), () => {});
    expect(await w.step()).toBe(-1);
  });

  it("pauses while hidden and asks at once when shown again", async () => {
    const w = new World();
    w.answers = [album("running")];
    new ProgressPoller(w.deps()).start(album("running"), () => {});
    await w.step();
    w.setVisible(false);
    expect(w.timers).toHaveLength(0);
    w.time += 60_000;
    w.setVisible(true);
    expect(await w.step()).toBe(0);
    expect(w.reads).toBe(2);
  });

  it("marks the answer stuck after 2 hours without a change", async () => {
    const w = new World();
    w.answers = [album("running")];
    const seen: Seen[] = [];
    new ProgressPoller(w.deps()).start(album("running"), (s) => seen.push(s));
    while (w.time < STUCK_MS + SLOW_MS) await w.step();
    expect(seen[0].stuck).toBe(false);
    expect(seen.at(-1)!.stuck).toBe(true);
  });

  it("keeps asking, more slowly, when an answer does not come (offline)", async () => {
    const w = new World();
    w.answers = [new Error("offline")];
    new ProgressPoller(w.deps()).start(album("running"), () => {});
    const waits = [await w.step(), await w.step(), await w.step(), await w.step(), await w.step()];
    expect(waits).toEqual([0, FAST_MS, FAST_MS, SLOW_MS, SLOW_MS]);
  });

  it("with a shared tab: only the leading tab asks; another tab hears its answers", async () => {
    const heard: ((a: Album) => void)[] = [];
    let grant: (() => void) | null = null;
    const share = (leads: boolean): TabShare => ({
      lead: (onLead) => { if (leads) onLead(); else grant = onLead; return () => {}; },
      publish: (a) => heard.forEach((fn) => fn(a)),
      listen: (fn) => { heard.push(fn); return () => {}; },
    });
    const w1 = new World();
    const w2 = new World();
    w1.answers = [album("staging")];
    const seen2: string[] = [];
    new ProgressPoller(w2.deps({ share: share(false) })).start(album("queued"), (s) => seen2.push(s.album.state));
    new ProgressPoller(w1.deps({ share: share(true) })).start(album("queued"), () => {});
    await w1.step();
    expect(w1.reads).toBe(1);
    expect(w2.timers).toHaveLength(0);
    expect(seen2).toEqual(["staging"]);
    expect(grant).not.toBeNull();   // waits for the lead
  });

  it("nextDelay is 5 s up to 3 unchanged answers, then 30 s", () => {
    expect([0, 1, 2, 3, 10].map(nextDelay)).toEqual([FAST_MS, FAST_MS, FAST_MS, SLOW_MS, SLOW_MS]);
  });
});

describe("states", () => {
  it("done and failed are final; the rest are not", () => {
    expect(["queued", "staging", "running", "loading"].some(isFinal)).toBe(false);
    expect(isFinal("done") && isFinal("failed")).toBe(true);
    expect(isKnown("loading") && !isKnown("exploded")).toBe(true);
  });

  it("marks the steps before the state done, the state now, the rest later", () => {
    expect(steps("running").map((s) => s.mark)).toEqual(["done", "done", "now", "later", "later"]);
    expect(steps("done").every((s) => s.mark === "done")).toBe(true);
    expect(steps("failed").some((s) => s.mark === "now")).toBe(false);
  });
});
