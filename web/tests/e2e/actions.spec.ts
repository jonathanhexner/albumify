// The one delete story (spec-122 R6, R11, T4.1, T5.2): Deleted list with its date, Restore and Undo, "delete for
// good now" behind the typed name (case ignored), an album still being made can't be deleted yet, and every
// dialog fits a phone screen.
import { ABSENT, ALBUM, PRESENT, expect, photos, pickFiles, resetTester, test } from "./recorded";

test.skip(!PRESENT, ABSENT);
test.beforeEach(async ({ request }) => resetTester(request));

async function softDelete(page: import("@playwright/test").Page) {
  await page.goto(`/albums/${ALBUM}`);
  await page.getByTestId("album-menu").click();
  await page.getByRole("menuitem", { name: "Delete album" }).click();
  await page.getByTestId("delete-dialog").getByRole("button", { name: "Delete", exact: true }).click();
  await expect(page).toHaveURL(/\/albums\?deleted=/);
}

test("the delete dialog fits the screen, says how long and that it still counts", async ({ page }) => {
  await page.goto(`/albums/${ALBUM}`);
  await page.getByTestId("album-menu").click();
  await page.getByRole("menuitem", { name: "Delete album" }).click();
  const dialog = page.getByTestId("delete-dialog");
  await expect(dialog).toContainText(/kept for 30 days, until \d{1,2} \w{3} \d{4}/);
  await expect(dialog).toContainText("It still counts as one of this month's albums");
  const box = (await dialog.boundingBox())!;
  const vp = page.viewportSize()!;
  expect(box.x).toBeGreaterThanOrEqual(0);
  expect(box.x + box.width).toBeLessThanOrEqual(vp.width);
  expect(box.y + box.height).toBeLessThanOrEqual(vp.height);
  await page.keyboard.press("Escape");                                   // Esc closes, nothing deleted
  await expect(dialog).not.toBeVisible();
  await page.goto("/albums");
  await expect(page.getByTestId("deleted")).toHaveCount(0);
});

test("deleted albums: listed with their date, hidden elsewhere, Undo brings one back", async ({ page }) => {
  await softDelete(page);
  await expect(page.locator(`[data-album="${ALBUM}"]`).locator(".stamp")).toHaveText(/Deleted, restorable until \d{1,2} \w{3} \d{4}/);
  await expect(page.getByTestId("deleted")).toContainText("Deleted albums still count toward this month");
  const res = await page.request.get(`/albums/${ALBUM}`);
  expect(res.status()).toBe(404);                                        // hidden from reads
  await page.getByTestId("snackbar").getByRole("button", { name: "Undo" }).click();
  await expect(page.locator(".cards .card h2", { hasText: "Budapest" })).toHaveCount(1);
  await expect(page.getByTestId("deleted")).toHaveCount(0);
});

test("delete for good needs the album's name typed, case ignored; then it is gone", async ({ page }) => {
  await softDelete(page);
  const row = page.locator(`[data-album="${ALBUM}"]`).first();
  await row.getByRole("button", { name: "Delete Budapest for good" }).click();
  const dialog = page.getByTestId("delete-dialog").filter({ visible: true });
  await expect(dialog).toContainText("This can't be undone");
  const go = dialog.getByRole("button", { name: "Delete for good" });
  await expect(go).toBeDisabled();
  await dialog.getByTestId("type-name").fill("budapes");
  await expect(go).toBeDisabled();
  await dialog.getByTestId("type-name").fill("  bUdApEsT ");
  await expect(go).toBeEnabled();
  await go.click();
  await expect(page).toHaveURL(/gone=/);
  await expect(page.getByTestId("snackbar")).toContainText("Budapest was deleted for good");
  await expect(page.getByTestId("deleted")).toHaveCount(0);
  await expect(page.locator(".cards .card h2", { hasText: "Budapest" })).toHaveCount(0);
});

test("from the album, 'Delete for good now instead' goes straight to the typed confirm", async ({ page }) => {
  await page.goto(`/albums/${ALBUM}`);
  await page.getByTestId("album-menu").click();
  await page.getByRole("menuitem", { name: "Delete album" }).click();
  await page.getByRole("button", { name: "Delete for good now instead" }).click();
  await expect(page.getByTestId("type-name")).toBeVisible();
});

test("an album still being made can't be deleted yet, and says so", async ({ page }) => {
  await page.goto("/upload");
  await pickFiles(page, () => page.getByTestId("choose").click(), photos(2));
  await expect(page).toHaveURL(/\/albums\/sim-/, { timeout: 30_000 });
  await page.getByTestId("album-menu").click();
  await expect(page.getByRole("menuitem", { name: "Delete album" })).toBeDisabled();
  await expect(page.locator(".menu")).toContainText("You can delete it once it's ready.");
});
