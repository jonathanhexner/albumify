// The public pages signed out (spec-122 R2, R3, R13, R15): landing (3 steps, examples), How it works, Privacy and
// Beta terms with the "Draft, not approved" banner, a privacy link in the footer of every page, and the basics of
// access (one h1, landmarks, labelled images and links, 44 px targets, no sideways scroll) at 390 and 1400 px.
import type { Page } from "@playwright/test";

import { ABSENT, ALBUM, PRESENT, expect, resetTester, test } from "./recorded";

test.skip(!PRESENT, ABSENT);

const PUBLIC = ["/", "/how", "/privacy", "/terms", "/showcase/budapest"];
const EVERY = [...PUBLIC, "/welcome", "/albums", `/albums/${ALBUM}`, `/albums/${ALBUM}/people`, `/albums/${ALBUM}/left-out`,
  "/upload", "/account", "/albums/not-a-real-album"];

/** What an automated check would flag first, done by hand (no extra package): landmarks, one h1, heading order,
 * image alternatives, link and button names, the page language. */
async function a11yProblems(page: Page): Promise<string[]> {
  return page.evaluate(() => {
    const out: string[] = [];
    if (!document.documentElement.lang) out.push("no lang on <html>");
    if (document.querySelectorAll("main").length !== 1) out.push(`${document.querySelectorAll("main").length} <main>`);
    if (!document.querySelector("footer nav[aria-label]")) out.push("no labelled footer nav");
    const h1 = document.querySelectorAll("h1").length;
    if (h1 !== 1) out.push(`${h1} h1`);
    let last = 1;
    for (const h of document.querySelectorAll("main h1, main h2, main h3, main h4")) {
      const level = Number(h.tagName[1]);
      if (level > last + 1) out.push(`heading jumps to ${h.tagName}: ${h.textContent?.slice(0, 30)}`);
      last = level;
    }
    for (const img of document.querySelectorAll("img")) if (!img.hasAttribute("alt")) out.push(`img without alt ${img.src.slice(-30)}`);
    for (const el of document.querySelectorAll<HTMLElement>("a, button")) {
      const name = (el.getAttribute("aria-label") ?? el.textContent ?? "").trim();
      if (!name && el.offsetParent !== null) out.push(`${el.tagName} without a name`);
    }
    for (const input of document.querySelectorAll<HTMLInputElement>("input:not([type=hidden])")) {
      if (input.offsetParent === null) continue;
      if (!input.closest("label") && !input.getAttribute("aria-label") && !document.querySelector(`label[for="${input.id}"]`)) out.push(`input ${input.name} without a label`);
    }
    return out;
  });
}

async function layoutProblems(page: Page): Promise<string[]> {
  return page.evaluate(() => {
    const out: string[] = [];
    if (document.documentElement.scrollWidth > window.innerWidth) out.push(`scrolls sideways ${document.documentElement.scrollWidth}`);
    for (const el of document.querySelectorAll<HTMLElement>("a, button, label.check")) {
      if (el.offsetParent === null || el.closest(".visually-hidden") || el.classList.contains("skip")) continue;
      const r = el.getBoundingClientRect();
      if (r.width > 0 && (r.width < 44 || r.height < 44)) out.push(`${el.tagName} "${(el.textContent ?? "").trim().slice(0, 30)}" ${Math.round(r.width)}x${Math.round(r.height)}`);
    }
    return out;
  });
}

test.beforeEach(async ({ request }) => {
  await resetTester(request);
});

test("the landing page: what it does in 3 steps, the way in, the examples", async ({ page }) => {
  const response = await page.goto("/");
  expect(response?.status()).toBe(200);
  expect(page.url()).not.toContain("/albums");   // no longer a redirect to the albums list
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("The best photos of your trip, picked for you.");
  await expect(page.locator(".landing-steps li")).toHaveCount(3);
  await expect(page.getByRole("link", { name: "Open Albumify" })).toHaveAttribute("href", "/albums");
  await expect(page.getByRole("link", { name: "See how it works" })).toHaveAttribute("href", "/how");
  // the tester build's stand-in example, said to be one
  const examples = page.getByTestId("examples");
  await expect(examples.getByRole("link", { name: "Open the example album Budapest" })).toBeVisible();
  await expect(examples.getByText(/Tester build: this example is one of the recorded trips/)).toBeVisible();
});

test("How it works: the steps a trip goes through, and what it doesn't do yet", async ({ page }) => {
  await page.goto("/how");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("How it works");
  for (const h of ["1. You upload", "2. We prepare the photos", "3. We choose", "4. We find the faces", "5. You get your album", "What it doesn't do yet"]) {
    await expect(page.getByRole("heading", { level: 2, name: h })).toBeVisible();
  }
  await expect(page.getByText(/originals are deleted 7 days after the upload/)).toBeVisible();
});

for (const [url, title] of [["/privacy", "Privacy"], ["/terms", "Beta terms"]] as const) {
  test(`${title}: the draft text under a "Draft, not approved" banner`, async ({ page }) => {
    await page.goto(url);
    await expect(page.getByRole("heading", { level: 1 })).toHaveText(title);
    const banner = page.getByTestId("draft-banner");
    await expect(banner).toBeVisible();
    await expect(banner).toContainText("Draft, not approved");
    // the banner sits above the text
    const [b, firstH2] = await Promise.all([banner.boundingBox(), page.locator("main h2").first().boundingBox()]);
    expect(b!.y).toBeLessThan(firstH2!.y);
    await expect(page.getByText(/lawyer/i)).toHaveCount(0);
  });
}

test("Privacy covers what is kept and for how long, faces, children, the consent date and shared links", async ({ page }) => {
  await page.goto("/privacy");
  for (const h of ["What we keep and for how long", "Deleting", "Faces", "Where your photos and faces are processed",
    "Friends, family and children in your photos", "Sharing", "Your choices and rights"]) {
    await expect(page.getByRole("heading", { level: 2, name: h, exact: true })).toBeVisible();
  }
  await expect(page.getByText(/deleted 7 days after your upload finishes/)).toBeVisible();
  await expect(page.getByText(/anyone who has the link/)).toBeVisible();
  await expect(page.getByText(/we recorded the date/)).toBeVisible();
});

test("every page has the privacy link in its footer, and it opens the privacy page", async ({ page }) => {
  for (const url of EVERY) {
    await page.goto(url);
    const link = page.getByRole("contentinfo").getByRole("link", { name: "Privacy", exact: true });
    await expect(link, url).toHaveCount(1);
    await expect(link, url).toHaveAttribute("href", "/privacy");
  }
  await page.goto(`/albums/${ALBUM}`);
  await page.getByRole("contentinfo").getByRole("link", { name: "Privacy", exact: true }).click();
  await expect(page).toHaveURL(/\/privacy$/);
  await expect(page.getByTestId("draft-banner")).toBeVisible();
});

for (const scheme of ["light", "dark"] as const) {
  test(`public pages: access basics, 44 px targets, no sideways scroll (${scheme})`, async ({ page }) => {
    await page.emulateMedia({ colorScheme: scheme });
    const check = async (url: string) => {
      expect(await a11yProblems(page), `${url} access`).toEqual([]);
      expect(await layoutProblems(page), `${url} layout`).toEqual([]);
    };
    for (const url of PUBLIC) {
      await page.goto(url);
      await check(url);
    }
    // the consent screen shows only to an account that has not agreed: withdraw first (beforeEach starts over)
    await page.goto("/account");
    await page.getByRole("button", { name: "Withdraw face grouping" }).click();
    await page.goto("/welcome");
    await expect(page.getByTestId("consent-form")).toBeVisible();
    await check("/welcome");
  });
}

test("the public pages can be used by keyboard alone: Tab reaches the way in and the privacy link", async ({ page }) => {
  await page.goto("/");
  const reached: string[] = [];
  let outline = "";
  for (let i = 0; i < 20 && !outline; i += 1) {
    await page.keyboard.press("Tab");
    const [text, inFooter, style] = await page.evaluate(() => {
      const el = document.activeElement as HTMLElement | null;
      return [el?.textContent?.trim() ?? "", Boolean(el?.closest("footer")), el ? getComputedStyle(el).outlineStyle : ""];
    });
    reached.push(text);
    if (inFooter && text === "Privacy") outline = style as string;
  }
  expect(reached).toContain("Open Albumify");
  expect(reached).toContain("Privacy");
  expect(outline, "the focused link shows where focus is").toBe("solid");
});
