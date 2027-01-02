// Google Photos tasks T1-T5 and T8 (docs/project/ux/google_photos_study/tasks.md), counted on phone (390 px,
// touch) and desktop (1400 px). Each test walks the shortest path, proves the task's success state, and fails if
// it used more taps than Google Photos (decision 34: never worse than Google).
import { readFileSync } from "node:fs";

import { ABSENT, ALBUM, PRESENT, Taps, expect, isPhone, judge, test } from "./recorded";

test.skip(!PRESENT, ABSENT);

test("T1 open the newest trip and look through it to the last day", async ({ page }, info) => {
  const taps = new Taps(page, isPhone(info));
  await page.goto("/albums");
  await taps.tap(page.locator(".card a").first());
  await expect(page.locator(".album-header h1")).toHaveText("Budapest");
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
