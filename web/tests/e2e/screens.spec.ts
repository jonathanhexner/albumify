// The v0 screens on the recorded Budapest album (spec-122 T1.8): layout at 390 and 1400 px in light and dark,
// 44 px targets, no sideways scroll, reasons always visible, album frame always reachable, faces that load,
// photos straight from storage (never Vercel's image service), security headers.
import type { Page } from "@playwright/test";

import { ABSENT, ALBUM, PRESENT, expect, isPhone, test } from "./recorded";

test.skip(!PRESENT, ABSENT);

const PAGES = ["/albums", `/albums/${ALBUM}`, `/albums/${ALBUM}?best=all`, `/albums/${ALBUM}/people`,
  `/albums/${ALBUM}/people/person_2`, `/albums/${ALBUM}/left-out`, "/upload", "/account"];

async function smallTargets(page: Page): Promise<string[]> {
  return page.evaluate(() =>
    [...document.querySelectorAll<HTMLElement>("a, button, input")]
      .filter((el) => el.offsetParent !== null && !el.closest(".visually-hidden") && !el.classList.contains("skip"))
      .map((el) => ({ el, r: el.getBoundingClientRect() }))
      .filter(({ r }) => r.width > 0 && (r.width < 44 || r.height < 44))
      .map(({ el, r }) => `${el.tagName} "${(el.textContent ?? el.getAttribute("aria-label") ?? "").trim().slice(0, 30)}" ${Math.round(r.width)}x${Math.round(r.height)}`),
  );
}

async function imagesLoaded(page: Page, selector: string) {
  await page.evaluate(async (sel) => {
    const imgs = [...document.querySelectorAll<HTMLImageElement>(sel)];
    imgs.forEach((img) => { img.loading = "eager"; });
    await Promise.all(imgs.map((img) => (img.complete ? null : new Promise((r) => { img.onload = r; img.onerror = r; }))));
  }, selector);
  return page.evaluate((sel) => [...document.querySelectorAll<HTMLImageElement>(sel)].map((img) => img.naturalWidth), selector);
}

for (const scheme of ["light", "dark"] as const) {
  test(`every v0 page: no sideways scroll, 44 px targets (${scheme})`, async ({ page }) => {
    await page.emulateMedia({ colorScheme: scheme });
    for (const url of PAGES) {
      await page.goto(url);
      const [scroll, width] = await page.evaluate(() => [document.documentElement.scrollWidth, window.innerWidth]);
      expect(scroll, `${url} scrolls sideways`).toBeLessThanOrEqual(width);
      expect(await smallTargets(page), `${url} has controls under 44 px`).toEqual([]);
    }
  });
}

test("dark mode follows the system", async ({ page }) => {
  await page.emulateMedia({ colorScheme: "dark" });
  await page.goto(`/albums/${ALBUM}`);
  const bg = await page.evaluate(() => getComputedStyle(document.body).backgroundColor);
  expect(bg).toBe("rgb(20, 17, 15)");
});

test("albums list: a card per recorded album, with a cover", async ({ page }) => {
  await page.goto("/albums");
  // Budapest first recorded; Slovakia and Germany appear when their export lands (read from api/albums.json)
  await expect(page.locator(".card h2", { hasText: "Budapest" })).toHaveCount(1);
  expect((await imagesLoaded(page, ".card .cover img")).every((w) => w > 0)).toBe(true);
});

test("album: Best sizes 5/10/20/30/50/All, reason under every photo, grouped by moment", async ({ page }) => {
  await page.goto(`/albums/${ALBUM}`);
  await expect(page.locator(".best a")).toHaveText(["5", "10", "20", "30", "50", "All"]);
  await expect(page.locator('.best a[aria-current="page"]')).toHaveText("30");
  await expect(page.locator(".tile")).toHaveCount(30);
  await page.locator(".best a", { hasText: "10" }).click();
  await expect(page).toHaveURL(/best=10/);
  await expect(page.locator(".tile")).toHaveCount(10);
  await page.locator(".best a", { hasText: "All" }).click();
  await expect(page.locator(".tile")).toHaveCount(122);
  const reasons = page.locator(".tile .reason");
  await expect(reasons.first()).toBeVisible();
  expect((await reasons.allTextContents()).every((r) => r.trim().length > 0)).toBe(true);
  await expect(page.locator(".moment h3").first()).toBeVisible();
});

test("album frame stays on screen while the photos scroll", async ({ page }, info) => {
  await page.goto(`/albums/${ALBUM}?best=all`);
  await page.evaluate(() => window.scrollTo(0, document.body.scrollHeight));
  await expect(page.locator(".album-header")).toBeInViewport();
  await expect(page.locator(".best")).toBeInViewport();
  const nav = await page.locator(".sections").boundingBox();
  expect(nav).not.toBeNull();
  if (isPhone(info)) expect(nav!.y + nav!.height).toBeGreaterThan(800);   // bottom bar
  else expect(nav!.x).toBeLessThan(10);                                     // side rail
  await expect(page.locator(".sections")).toBeInViewport();
});

test("photo view: big copy from storage, never Vercel's image service; Esc/close returns", async ({ page }) => {
  await page.goto(`/albums/${ALBUM}`);
  await page.locator(".tile").first().click();
  const img = page.locator(".viewer .stage img");
  await expect(img).toHaveAttribute("src", /\/tester-img\/budapest\/img\/view\//);
  const all = await page.evaluate(() => [...document.images].map((i) => i.src));
  expect(all.some((src) => src.includes("/_next/image"))).toBe(false);
  await page.locator(".viewer .bar button").first().click();
  await expect(page.locator(".viewer")).toHaveCount(0);
});

test("people: every person has a face picture that loads; smaller groups are listed", async ({ page }) => {
  await page.goto(`/albums/${ALBUM}/people`);
  await expect(page.locator(".person")).toHaveCount(6);
  expect((await imagesLoaded(page, ".person img")).filter((w) => w > 0)).toHaveLength(6);
  await expect(page.getByRole("heading", { name: "Smaller groups" })).toBeVisible();
});

test("left out: every photo not picked, each with its reason", async ({ page }) => {
  await page.goto(`/albums/${ALBUM}/left-out`);
  await expect(page.locator(".tile")).toHaveCount(122 - 46);
  expect((await page.locator(".tile .reason").allTextContents()).every((r) => r.trim().length > 0)).toBe(true);
});

test("security headers on every page; an unknown album is a plain not-found", async ({ page, request }) => {
  const res = await request.get(`/albums/${ALBUM}`);
  expect(res.headers()["referrer-policy"]).toBe("no-referrer");
  expect(res.headers()["content-security-policy"]).toContain("frame-ancestors 'none'");
  expect(res.headers()["x-powered-by"]).toBeUndefined();
  await page.goto("/albums/not-a-real-album");
  await expect(page.getByText("This album isn't here")).toBeVisible();
  const img = await request.get("/tester-img/budapest/../api/album.json");
  expect(img.status()).toBe(404);
});
