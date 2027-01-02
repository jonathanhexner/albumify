// Shared e2e helpers: the recorded Budapest album, a skip when the recording is absent, and a tap counter that
// follows the counting rules of docs/project/ux/google_photos_study/tasks.md (a tap, a key, a gesture or typing
// into one field counts 1; scrolling to look at photos does not).
import { existsSync, readFileSync } from "node:fs";
import path from "node:path";

import { test as base, expect, type Locator, type Page, type TestInfo } from "@playwright/test";

const ROOT = process.env.ALBUMIFY_RECORDED_DIR ?? "D:/albumify-recorded";
export const PRESENT = existsSync(path.join(ROOT, "budapest", "api", "album.json"));

function budapestId(): string {
  if (!PRESENT) return "absent";
  const checks = JSON.parse(readFileSync(path.join(ROOT, "api", "checks.json"), "utf-8"));
  return checks.trips.budapest.run_id as string;
}

export const ALBUM = budapestId();

// each spec file starts with test.skip(!PRESENT, ABSENT): a whole-file skip, so CI runs nothing that needs photos
export const test = base;
export const ABSENT = "recorded albums (D:\\albumify-recorded) are not on this machine";
export { expect };

export const isPhone = (info: TestInfo) => info.project.name === "phone";

/** Every user action goes through here so the count is honest. */
export class Taps {
  count = 0;

  constructor(
    private readonly page: Page,
    private readonly phone: boolean,
  ) {}

  async tap(target: Locator) {
    this.count += 1;
    if (this.phone) await target.tap();
    else await target.click();
  }

  async key(key: string) {
    this.count += 1;
    await this.page.keyboard.press(key);
  }

  async type(target: Locator, text: string) {
    this.count += 1;
    await target.fill(text);
  }

  /** A one-finger swipe on the phone, as real touch events (Chromium DevTools protocol). */
  async swipe(direction: "left" | "right" | "down") {
    this.count += 1;
    const vp = this.page.viewportSize()!;
    const cx = vp.width / 2;
    const cy = vp.height / 2;
    const to = { left: [cx - 180, cy], right: [cx + 180, cy], down: [cx, cy + 260] }[direction];
    const cdp = await this.page.context().newCDPSession(this.page);
    await cdp.send("Input.dispatchTouchEvent", { type: "touchStart", touchPoints: [{ x: cx, y: cy }] });
    for (let i = 1; i <= 8; i += 1) {
      const x = cx + ((to[0] - cx) * i) / 8;
      const y = cy + ((to[1] - cy) * i) / 8;
      await cdp.send("Input.dispatchTouchEvent", { type: "touchMove", touchPoints: [{ x, y }] });
    }
    await cdp.send("Input.dispatchTouchEvent", { type: "touchEnd", touchPoints: [] });
    await cdp.detach();
  }
}

/** Google Photos baselines (tasks.md, reconstructed from help pages): the most taps Albumify may use. */
export const GOOGLE = {
  T1: { phone: 3, desktop: 2 },
  T2: { phone: 4, desktop: 4 },
  T3: { phone: 2, desktop: 2 },
  T4: { phone: 3, desktop: 2 },
  T5: { phone: 3, desktop: 3 },
  T8: { phone: 3, desktop: 2 },
} as const;

export type TaskId = keyof typeof GOOGLE;

export function limit(task: TaskId, info: TestInfo): number {
  return GOOGLE[task][isPhone(info) ? "phone" : "desktop"];
}

/** Record the count in the test report and fail above the Google baseline. */
export function judge(task: TaskId, taps: Taps, info: TestInfo) {
  const max = limit(task, info);
  info.annotations.push({ type: "taps", description: `${task} ${info.project.name}: ${taps.count} (Google ${max})` });
  console.log(`TAPS ${task} ${info.project.name}: ${taps.count} vs Google ${max}`);
  expect(taps.count, `${task} took ${taps.count} taps; Google Photos needs ${max}`).toBeLessThanOrEqual(max);
}
