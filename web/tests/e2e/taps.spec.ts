// Google Photos tasks T1-T5, T8-T11 and T13 (docs/project/ux/google_photos_study/tasks.md), counted on phone (390 px,
// touch) and desktop (1400 px). Each test walks the shortest path, proves the task's success state, and fails if
// it used more taps than Google Photos (decision 34: never worse than Google).
import { readFileSync } from "node:fs";

import type { Page } from "@playwright/test";

import { ABSENT, ALBUM, GOOGLE_T11_DROP, PRESENT, Taps, expect, isPhone, judge, photos, pickFiles, resetTester, test, tripOf200 } from "./recorded";

test.skip(!PRESENT, ABSENT);
test.beforeEach(async ({ request }) => resetTester(request));

test("T1 open the newest trip and look through it to the last day", async ({ page }, info) => {
  const taps = new Taps(page, isPhone(info));
  await page.goto("/albums");
  const newest = (await page.locator(".card h2").first().textContent())!;   // the first card is the newest trip
  await taps.tap(page.locator(".card a").first());
  await expect(page.locator(".album-header h1")).toHaveText(newest);
  // browsing: scroll to the end (not counted), every moment reachable by scrolling only
  await page.evaluate(() => window.scrollTo(0, document.body.scrollHeight));
  await expect(page.locator(".moment").last()).toBeInViewport();
  judge("T1", taps, info);
});

test("T2 open a photo, look at the next two, go back to the album", async ({ page }, info) => {
  const phone = isPhone(info);
  const taps = new Taps(page, phone);
  await page.goto(`/albums/${ALBUM}`);
  const tile = page.locator(".tile").nth(4);
  await tile.scrollIntoViewIfNeeded();
  const before = await page.evaluate(() => window.scrollY);
  await taps.tap(tile);
  const counter = page.locator(".viewer .count");
  await expect(counter).toHaveText(/^5 of /);
  if (phone) {
    await taps.swipe("left");
    await expect(counter).toHaveText(/^6 of /);
    await taps.swipe("left");
    await expect(counter).toHaveText(/^7 of /);
    await taps.swipe("down");
  } else {
    await taps.key("ArrowRight");
    await expect(counter).toHaveText(/^6 of /);
    await taps.key("ArrowRight");
    await expect(counter).toHaveText(/^7 of /);
    await taps.key("Escape");
  }
  await expect(page.locator(".viewer")).toHaveCount(0);
  expect(Math.abs((await page.evaluate(() => window.scrollY)) - before)).toBeLessThan(4);
  await expect(page.locator(".tile").nth(6)).toBeFocused();
  judge("T2", taps, info);
});

test("T3 find out why this photo made the album, and when it was taken", async ({ page }, info) => {
  const taps = new Taps(page, isPhone(info));
  await page.goto(`/albums/${ALBUM}`);
  await taps.tap(page.locator(".tile").first());
  await expect(page.getByTestId("why")).toBeVisible();
  await expect(page.getByTestId("why")).not.toBeEmpty();
  await expect(page.getByTestId("when")).toBeVisible();
  await expect(page.getByTestId("when")).toHaveText(/\d{4}|No date/);
  judge("T3", taps, info);
});

test("T4 see who was on this trip and open one person", async ({ page }, info) => {
  const taps = new Taps(page, isPhone(info));
  await page.goto("/albums");
  await taps.tap(page.locator(".card a").first());
  await taps.tap(page.locator(".faces .face-link").first());
  await expect(page).toHaveURL(/\/people\/person_/);
  await expect(page.locator(".profile img")).toBeVisible();
  judge("T4", taps, info);
});

test("T5 name that person Anna", async ({ page }, info) => {
  const taps = new Taps(page, isPhone(info));
  const person = isPhone(info) ? "person_5" : "person_1";  // each project names a different person
  await page.goto(`/albums/${ALBUM}/people/${person}`);
  await taps.tap(page.locator(".profile .name-btn"));
  await taps.type(page.locator("#person-name"), "Anna");
  await taps.key("Enter");
  await expect(page.locator(".profile .name-btn")).toHaveText("Anna");
  judge("T5", taps, info);
  // the name shows on the people grid too (checking is not counted)
  await page.goto(`/albums/${ALBUM}/people`);
  await expect(page.locator(`[data-person="${person}"] .who`)).toHaveText("Anna");
});

test("T8 save this photo to the device", async ({ page }, info) => {
  const taps = new Taps(page, isPhone(info));
  await page.goto(`/albums/${ALBUM}`);
  await taps.tap(page.locator(".tile").first());
  const download = page.waitForEvent("download");
  await taps.tap(page.locator(".viewer a[download]"));
  const file = await download;
  expect(file.suggestedFilename()).toMatch(/^\d{8}_\d{6}\.jpg$/);
  const bytes = readFileSync(await file.path());
  expect(bytes.subarray(0, 2).toString("hex")).toBe("ffd8");   // a JPEG
  expect(bytes.length).toBeGreaterThan(50_000);                  // the big copy, not a thumbnail
  judge("T8", taps, info);
});

// --- T9-T11 (spec-122 W3-W5): save Best 30, delete + restore, upload and follow to Ready ---

test("T9 put the Best 30 on the device", async ({ page }, info) => {
  test.setTimeout(60_000);
  const taps = new Taps(page, isPhone(info));
  await page.goto(`/albums/${ALBUM}`);
  const files: string[] = [];
  page.on("download", (d) => files.push(d.suggestedFilename()));
  await taps.tap(page.getByRole("button", { name: "Save Best 30" }));
  await expect.poll(() => files.length, { timeout: 30_000 }).toBe(30);
  expect(new Set(files).size).toBe(30);                      // 30 different photos, one file each
  judge("T9", taps, info);
});

test("T10 delete the album, get it back, say how long it would have stayed", async ({ page }, info) => {
  const taps = new Taps(page, isPhone(info));
  await page.goto(`/albums/${ALBUM}`);
  await taps.tap(page.getByTestId("album-menu"));
  await taps.tap(page.getByRole("menuitem", { name: "Delete album" }));
  const dialog = page.getByTestId("delete-dialog");
  await expect(dialog).toContainText("kept for 30 days");   // how long, before deleting
  await expect(dialog).toContainText("still counts");
  await taps.tap(dialog.getByRole("button", { name: "Delete", exact: true }));
  await expect(page).toHaveURL(/\/albums\?deleted=/);
  await expect(page.getByTestId("snackbar")).toContainText("kept for 30 days");
  const row = page.locator(`[data-album="${ALBUM}"]`, { hasText: "Deleted, restorable until" });   // where to find it
  await expect(row).toBeVisible();
  await expect(page.locator(".cards .card h2", { hasText: "Budapest" })).toHaveCount(0);
  await taps.tap(row.getByRole("button", { name: "Restore Budapest" }));
  await expect(page.locator(".cards .card h2", { hasText: "Budapest" })).toHaveCount(1);
  await expect(page.getByTestId("deleted")).toHaveCount(0);
  judge("T10", taps, info);
});

async function followToReady(page: Page) {
  await expect(page).toHaveURL(/\/albums\/sim-/, { timeout: 60_000 });
  await expect(page.getByTestId("can-close")).toBeVisible();          // the tester knows they can leave
  await expect(page.getByTestId("wait")).toBeVisible();               // and how long it takes
  await expect(page.locator(".tile").first()).toBeVisible({ timeout: 40_000 });   // Ready: the album opens
}

test("T11 make an album from 200 photos and follow it until it opens", async ({ page }, info) => {
  test.setTimeout(120_000);
  const taps = new Taps(page, isPhone(info));
  await page.goto("/albums");
  await pickFiles(page, () => taps.tap(page.getByTestId("new-album")), tripOf200());
  const refused = page.getByTestId("refused").locator("li");          // the 2 refused files, each explained
  await expect(refused).toHaveCount(2);
  await expect(refused.filter({ hasText: "beach.mov" })).toContainText("Not a photo we can read");
  await expect(refused.filter({ hasText: "panorama.jpg" })).toContainText("Over 25 MB");
  await expect(page.getByTestId("cost")).toContainText("198 of the 3,000 photos");
  await expect(page.getByTestId("estimate")).toBeVisible();
  await followToReady(page);
  judge("T11", taps, info);
});

test("T11 by drag and drop on the Albums page (desktop)", async ({ page }, info) => {
  test.skip(isPhone(info), "phones have no drag and drop");
  test.setTimeout(90_000);
  const taps = new Taps(page, false);
  await page.goto("/albums");
  await page.waitForLoadState("networkidle");          // a real drag comes after the page is live
  await taps.drop(photos(12));
  await expect(page.getByTestId("ticket")).toBeVisible();
  await followToReady(page);
  info.annotations.push({ type: "taps", description: `T11 drop: ${taps.count} (Google ${GOOGLE_T11_DROP})` });
  console.log(`TAPS T11-drop desktop: ${taps.count} vs Google ${GOOGLE_T11_DROP}`);
  expect(taps.count).toBeLessThanOrEqual(GOOGLE_T11_DROP);
});

// --- T13 (spec-123): share the Best 30 with a link family can open without an account ---

test("T13 share the Best 30 with a link family can open", async ({ page, context, browser }, info) => {
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  const taps = new Taps(page, isPhone(info));
  await page.goto(`/albums/${ALBUM}`);
  await taps.tap(page.getByTestId("share"));
  await taps.tap(page.getByTestId("share-create"));
  await expect(page.getByTestId("share-status")).toContainText("Link copied");
  const link = await page.evaluate(() => navigator.clipboard.readText());
  expect(link).toMatch(/\/s#[A-Za-z0-9_-]{32}$/);
  // success: the copied link opens the Best 30 in a browser with no session (checking is not counted)
  const family = await browser.newContext();
  const viewer = await family.newPage();
  await viewer.goto(link);
  await expect(viewer.locator(".tile")).toHaveCount(30);
  await family.close();
  judge("T13", taps, info);
});
