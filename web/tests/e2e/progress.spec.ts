// Progress (spec-122 R5, T3.4): each state in plain words on the itinerary, the photos received and where the
// others went, one time estimate, safe to close, Albums reachable from every state, and at Ready this upload's
// album opens by itself.
import { ABSENT, PRESENT, expect, photos, pickFiles, resetTester, test } from "./recorded";

test.skip(!PRESENT, ABSENT);
test.beforeEach(async ({ request }) => resetTester(request));

const WORDS = ["Waiting", "Preparing photos", "Choosing", "Saving", "Ready"];

test("plain-word states in order, counts that add up, then this upload's album", async ({ page }) => {
  test.setTimeout(90_000);
  await page.goto("/upload");
  const files = [...photos(6), { name: "clip.mov", mimeType: "video/quicktime", buffer: Buffer.alloc(10), lastModified: 0 }];
  await pickFiles(page, () => page.getByTestId("choose").click(), files);
  await page.getByTestId("ticket").getByLabel("Trip name").fill("Lisbon with Dana");
  await expect(page).toHaveURL(/\/albums\/sim-/, { timeout: 30_000 });
  const url = page.url();

  await expect(page.getByTestId("received")).toHaveText("6 photos received");
  await expect(page.locator(".facts")).toContainText("You chose 7: 1 couldn't be used, 6 were sent.");
  await expect(page.getByTestId("can-close")).toContainText("You can close this page");
  await expect(page.locator(".itinerary li")).toHaveText(WORDS);
  await expect(page.getByRole("link", { name: "Albums" })).toBeVisible();        // back from every state

  const seen: string[] = [];
  await expect.poll(async () => {
    const [word] = await page.getByTestId("state").allTextContents();   // gone once the album shows: no waiting
    if (word && seen.at(-1) !== word) seen.push(word);
    return page.locator(".tile").count();
  }, { timeout: 40_000, intervals: [250] }).toBeGreaterThan(0);
  expect(seen.length).toBeGreaterThanOrEqual(2);
  const order = seen.filter((w) => WORDS.includes(w)).map((w) => WORDS.indexOf(w));
  expect(order).toEqual([...order].sort((a, b) => a - b));                        // never goes backwards
  expect(page.url()).toBe(url);                                                    // the same album, now Ready
  await expect(page.locator(".album-header h1")).toHaveText("Lisbon with Dana");  // the name typed while sending
});

test("an album still being made shows its state on the Albums card", async ({ page }) => {
  await page.goto("/upload");
  await pickFiles(page, () => page.getByTestId("choose").click(), photos(2));
  await expect(page).toHaveURL(/\/albums\/sim-/, { timeout: 30_000 });
  const id = page.url().split("/albums/")[1];
  await page.goto("/albums");
  const card = page.locator(`.card[data-album="${id}"]`);
  await expect(card.locator(".state")).toHaveText(/Waiting|Preparing photos|Choosing|Saving/);
  await expect(card).toContainText("2 photos received");
});

test("the state route answers without cache", async ({ page, request }) => {
  await page.goto("/upload");
  await pickFiles(page, () => page.getByTestId("choose").click(), photos(1));
  await expect(page).toHaveURL(/\/albums\/sim-/, { timeout: 30_000 });
  const res = await request.get(`${new URL(page.url()).pathname}/state`);
  expect(res.headers()["cache-control"]).toContain("no-store");
  expect(["queued", "staging", "running", "loading", "done"]).toContain((await res.json()).state);
});
