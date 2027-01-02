// spec-123 R7, R10, R11: share links on the recorded Budapest album, on phone (390 px) and desktop (1400 px).
// The owner makes and copies a link, changes what it shows and turns it off; the viewer opens it in a fresh browser
// (no cookies, no session) and sees only the shared photos, never indexed, with the token kept out of every URL
// the browser sends.
import type { Browser, BrowserContext, Page, TestInfo } from "@playwright/test";

import { ABSENT, ALBUM, PRESENT, Taps, expect, isPhone, resetTester, test } from "./recorded";

test.skip(!PRESENT, ABSENT);
test.beforeEach(async ({ request, context }) => {
  await resetTester(request);
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
});

const TOKEN_LINK = /\/s#([A-Za-z0-9_-]{32})$/;

async function createLink(page: Page): Promise<string> {
  await page.goto(`/albums/${ALBUM}`);
  await page.getByTestId("share").click();
  await expect(page).toHaveURL(new RegExp(`/albums/${ALBUM}/share\\?best=30$`));
  await page.getByTestId("share-create").click();
  await expect(page.getByTestId("share-status")).toContainText("Link copied");
  const url = await page.getByTestId("share-url").inputValue();
  expect(url).toMatch(TOKEN_LINK);
  return url;
}

/** A browser with nothing of the owner's: no cookies, no storage, the project's screen. */
async function stranger(browser: Browser, info: TestInfo): Promise<BrowserContext> {
  const phone = isPhone(info);
  return browser.newContext({
    viewport: phone ? { width: 390, height: 844 } : { width: 1400, height: 900 },
    isMobile: phone, hasTouch: phone, deviceScaleFactor: phone ? 2 : 1, acceptDownloads: true,
  });
}

async function noSidewaysScroll(page: Page) {
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
}

test("owner: create and copy, hide a photo, show named people, turn off", async ({ page }) => {
  const url = await createLink(page);
  expect(await page.evaluate(() => navigator.clipboard.readText())).toBe(url);
  const panel = page.getByTestId("share-panel");
  await expect(panel).toContainText("Shows Best 30");
  await expect(panel).toContainText("Never ends");
  await noSidewaysScroll(page);

  await page.locator(".share-photos .tile").first().click();
  await expect(panel).toContainText("1 photo hidden");
  await expect(page.locator(".share-photos .tile").first()).toHaveAttribute("aria-pressed", "true");

  await page.getByTestId("share-expiry").selectOption("7");
  await expect(panel).toContainText("Ends on");
  expect(await page.getByTestId("share-url").inputValue()).toBe(url);          // the same link throughout

  await page.getByTestId("share-stop").click();
  const dialog = page.getByTestId("stop-dialog");
  await expect(dialog).toContainText("stops working now");
  await dialog.getByRole("button", { name: "Turn off", exact: true }).click();
  await expect(page.getByTestId("share-status")).toContainText("Link turned off");
  await expect(page.getByTestId("share-create")).toBeVisible();
});

test("viewer: opens signed out, only the shared photos, never indexed, token never in a URL", async ({ page, browser }, info) => {
  const url = await createLink(page);
  await page.locator(".share-photos .tile").nth(2).click();                      // hide the third photo
  await expect(page.getByTestId("share-panel")).toContainText("1 photo hidden");

  const context = await stranger(browser, info);
  const viewer = await context.newPage();
  const token = url.match(TOKEN_LINK)![1];
  const sent: string[] = [];
  viewer.on("request", (r) => sent.push(r.url()));
  const opened = viewer.waitForResponse((r) => r.url().endsWith("/s/open"));
  const response = await viewer.goto(url);
  expect(response!.headers()["x-robots-tag"]).toBe("noindex, nofollow");
  expect(response!.headers()["referrer-policy"]).toBe("no-referrer");
  expect(response!.headers()["cache-control"]).toContain("no-store");
  const open = await opened;
  expect(open.headers()["x-robots-tag"]).toBe("noindex, nofollow");
  expect(open.request().postDataJSON()).toEqual({ token });

  await expect(viewer.getByTestId("shared-album")).toBeVisible();
  await expect(viewer.locator("h1")).toHaveText("Budapest");
  await expect(viewer.locator(".tile")).toHaveCount(29);
  await expect(viewer.locator(".summary")).toHaveText("29 photos");
  await expect(viewer.locator('meta[name="robots"]')).toHaveAttribute("content", /noindex/);
  await expect(viewer.locator('a[href^="/albums"], a[href^="/account"], a[href^="/upload"]')).toHaveCount(0);
  await expect(viewer.getByTestId("shared-people")).toHaveCount(0);
  await expect(viewer.locator("body")).not.toContainText(/Left out|Developer|Sign out|Account/);
  await noSidewaysScroll(viewer);

  await viewer.locator(".tile").first().click();
  const counter = viewer.locator(".viewer .count");
  await expect(counter).toHaveText("1 of 29");
  if (isPhone(info)) await new Taps(viewer, true).swipe("left");              // phones swipe; the arrows are for mice
  else await viewer.keyboard.press("ArrowRight");
  await expect(counter).toHaveText("2 of 29");
  const download = viewer.waitForEvent("download");
  await viewer.locator(".viewer .bar .tap.solid").click();
  expect((await download).suggestedFilename()).toMatch(/^(\d{8}_\d{6}|photo_\d{2})\.jpg$/);

  expect(sent.filter((u) => u.includes(token))).toEqual([]);                    // after the # only, never sent
  await context.close();
});

test("viewer: named people only when the owner turns them on", async ({ page, browser }, info) => {
  await page.goto(`/albums/${ALBUM}/people/person_2`);
  await page.locator(".profile .name-btn").click();
  await page.locator("#person-name").fill("Anna");
  await page.keyboard.press("Enter");
  await expect(page.locator(".profile .name-btn")).toHaveText("Anna");
  const url = await createLink(page);
  await page.getByTestId("share-people").check();
  await expect(page.getByTestId("share-people")).toBeChecked();
  await expect(page.getByTestId("share-panel")).not.toHaveAttribute("aria-busy", "true");

  const context = await stranger(browser, info);
  const viewer = await context.newPage();
  await viewer.goto(url);
  const people = viewer.getByTestId("shared-people");
  await expect(people).toBeVisible();
  await expect(people.locator("figcaption")).toHaveText(["Anna"]);              // the unnamed groups never
  await context.close();
});

test("viewer: a turned-off, unknown or missing link says so and shows nothing", async ({ page, browser }, info) => {
  const url = await createLink(page);
  await page.getByTestId("share-stop").click();
  await page.getByTestId("stop-dialog").getByRole("button", { name: "Turn off", exact: true }).click();
  await expect(page.getByTestId("share-create")).toBeVisible();

  const context = await stranger(browser, info);
  const viewer = await context.newPage();
  for (const link of [url, url.replace(/#.*/, "#AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"), url.replace(/#.*/, "")]) {
    await viewer.goto("about:blank");
    await viewer.goto(link);
    await expect(viewer.getByTestId("link-off")).toContainText("turned off or has ended");
    await expect(viewer.locator(".tile")).toHaveCount(0);
  }
  await context.close();
});
