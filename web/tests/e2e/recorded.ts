// Shared e2e helpers: the recorded Budapest album, a skip when the recording is absent, and a tap counter that
// follows the counting rules of docs/project/ux/google_photos_study/tasks.md (a tap, a key, a gesture or typing
// into one field counts 1; scrolling to look at photos does not).
import { existsSync, mkdirSync, readFileSync, utimesSync, writeFileSync } from "node:fs";
import path from "node:path";

import { test as base, expect, type APIRequestContext, type Locator, type Page, type TestInfo } from "@playwright/test";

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

/** Tester "Start over": the recorded feed forgets made albums, deletes and renames (each test starts clean). */
export async function resetTester(request: APIRequestContext) {
  expect((await request.post("/tester/reset", { maxRedirects: 0 })).status()).toBe(303);
}

export interface TestFile {
  name: string;
  mimeType: string;
  buffer: Buffer;
  lastModified: number;
}

const TRIP_DAY = Date.parse("2025-06-03T09:00:00Z");

/** `n` made-up JPEGs of `bytes` each (zeros: the tester build never reads them), taken over three days. */
export function photos(n: number, bytes = 20_000, prefix = "IMG_"): TestFile[] {
  return Array.from({ length: n }, (_, i) => ({
    name: `${prefix}${String(1000 + i)}.jpg`, mimeType: "image/jpeg", buffer: Buffer.alloc(bytes), lastModified: TRIP_DAY + (i % 3) * 86_400_000,
  }));
}

/** tasks.md T11's upload: 200 files, one a video, one over 25 MB (2 refused, each with its reason). */
export function tripOf200(): TestFile[] {
  return [
    ...photos(198),
    { name: "beach.mov", mimeType: "video/quicktime", buffer: Buffer.alloc(5_000), lastModified: TRIP_DAY },
    { name: "panorama.jpg", mimeType: "image/jpeg", buffer: Buffer.alloc(26 * 1024 * 1024), lastModified: TRIP_DAY },
  ];
}

/** `n` JPEG files on disk with a fixed date (the resume check matches by name, size and date; files made in memory
 * get a new date each time they are picked). Kept under the pytest temp folder, off C:. */
export function photosOnDisk(n: number, bytes: number, folder: string): string[] {
  const dir = path.join(process.env.E2E_FILES_DIR ?? "D:/pytest-tmp/e2e-photos", folder);
  mkdirSync(dir, { recursive: true });
  return Array.from({ length: n }, (_, i) => {
    const file = path.join(dir, `DSC_${String(i).padStart(4, "0")}.jpg`);
    writeFileSync(file, Buffer.alloc(bytes, i));
    utimesSync(file, TRIP_DAY / 1000, TRIP_DAY / 1000);
    return file;
  });
}

/** Pick files through the system picker opened by `open` (the picker itself is not counted). */
export async function pickFiles(page: Page, open: () => Promise<void>, files: TestFile[] | string[]) {
  const chooser = page.waitForEvent("filechooser");
  await open();
  const picked = await chooser;
  if (typeof files[0] === "string") await picked.setFiles(files as string[]);   // paths on disk keep their date
  else await picked.setFiles((files as TestFile[]).map(({ name, mimeType, buffer }) => ({ name, mimeType, buffer })));
}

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

  /** Photos dropped from the computer onto the page: one gesture. */
  async drop(files: TestFile[]) {
    this.count += 1;
    await this.page.evaluate((list) => {
      const dt = new DataTransfer();
      for (const f of list) dt.items.add(new File([new Uint8Array(f.size)], f.name, { type: f.type, lastModified: f.lastModified }));
      for (const type of ["dragover", "drop"]) window.dispatchEvent(new DragEvent(type, { dataTransfer: dt, bubbles: true, cancelable: true }));
    }, files.map((f) => ({ name: f.name, type: f.mimeType, size: f.buffer.length, lastModified: f.lastModified })));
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
  T9: { phone: 3, desktop: 2 },     // Albumify target (Google: Android ~33, iOS ~90; desktop 2 with a ZIP)
  T10: { phone: 7, desktop: 5 },
  T11: { phone: 4, desktop: 2 },    // + the system picker, not counted on either side
  T13: { phone: 3, desktop: 3 },    // share an album by link: Share, Create link, Copy link (spec-123, help pages)
} as const;

/** Google desktop T11 by drag and drop (tasks.md: "or drag-drop 1"). */
export const GOOGLE_T11_DROP = 1;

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
