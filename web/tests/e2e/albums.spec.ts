// Albums list (spec-122 R6, T4.1): a card per album with its state, New album and Account in reach, this month's
// usage, a made album first, and deleted albums under "Deleted, restorable until <date>" (the delete story itself is
// in actions.spec.ts).
import { ABSENT, ALBUM, PRESENT, expect, photos, pickFiles, resetTester, test } from "./recorded";

test.skip(!PRESENT, ABSENT);
test.beforeEach(async ({ request }) => resetTester(request));

test("one card per album with its state word; New album and Account in the header", async ({ page }) => {
  await page.goto("/albums");
  const cards = page.locator(".cards .card");
  await expect(cards.first()).toBeVisible();
  for (const state of await cards.locator(".state").allTextContents()) expect(state).toBe("Ready");
  await expect(page.getByTestId("new-album")).toHaveText("New album");
  await expect(page.getByRole("link", { name: "Account" })).toBeVisible();
  await expect(page.getByTestId("usage")).toHaveText("This month: 0 of 3 albums, 0 of 3,000 photos. Resets 1 Feb 2027.");
});

test("a new album comes first; a deleted one moves under Deleted with its date", async ({ page }) => {
  await page.goto("/upload");
  await pickFiles(page, () => page.getByTestId("choose").click(), photos(3));
  await expect(page).toHaveURL(/\/albums\/sim-/, { timeout: 30_000 });
  const id = page.url().split("/albums/")[1];
  await page.goto("/albums");
  await expect(page.locator(".cards .card").first()).toHaveAttribute("data-album", id);

  await page.goto(`/albums/${ALBUM}`);
  await page.getByTestId("album-menu").click();
  await page.getByRole("menuitem", { name: "Delete album" }).click();
  await page.getByTestId("delete-dialog").getByRole("button", { name: "Delete", exact: true }).click();
  const shelf = page.getByTestId("deleted");
  await expect(shelf.getByRole("heading")).toHaveText("Deleted albums");
  await expect(shelf.locator(".shelf-row")).toHaveCount(1);
  await expect(shelf.locator(".stamp")).toHaveText(/^Deleted, restorable until \d{1,2} \w{3} \d{4}$/);
});
