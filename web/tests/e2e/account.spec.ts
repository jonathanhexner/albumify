// Account basics (spec-122 R12, T5.3): this month's usage in the same numbers as the Albums page (and they move
// together after an upload), the developer view switch kept across a reload, and sign out as a placeholder in the
// tester build.
import { ABSENT, PRESENT, expect, photos, pickFiles, resetTester, test } from "./recorded";

test.skip(!PRESENT, ABSENT);
test.beforeEach(async ({ request }) => resetTester(request));

async function numbers(page: import("@playwright/test").Page) {
  await page.goto("/albums");
  const line = (await page.getByTestId("usage").textContent())!;
  await page.goto("/account");
  const meters = await page.locator(".meter-num").allTextContents();
  return { line, meters };
}

test("the same usage numbers on Albums and Account, and both count a new album", async ({ page }) => {
  const before = await numbers(page);
  expect(before.line).toContain("0 of 3 albums, 0 of 3,000 photos");
  expect(before.meters).toEqual(["0 of 3", "0 of 3,000"]);
  await page.goto("/upload");
  await pickFiles(page, () => page.getByTestId("choose").click(), photos(4));
  await expect(page).toHaveURL(/\/albums\/sim-/, { timeout: 30_000 });
  const after = await numbers(page);
  expect(after.line).toContain("1 of 3 albums, 4 of 3,000 photos");
  expect(after.meters).toEqual(["1 of 3", "4 of 3,000"]);
  await expect(page.getByTestId("account-usage")).toContainText("Counts start again on 1 Feb 2027");
});

test("the developer view switch is kept across a reload", async ({ page, context }) => {
  await context.clearCookies();
  await page.goto("/account");
  await page.waitForLoadState("networkidle");                      // the switch works once the page is live
  const sw = page.getByTestId("dev-switch");
  await expect(sw).toHaveAttribute("aria-checked", "false");
  await sw.click();
  await expect(sw).toHaveAttribute("aria-checked", "true");
  await page.reload();
  await expect(page.getByTestId("dev-switch")).toHaveAttribute("aria-checked", "true");
  await page.getByTestId("dev-switch").click();
});

test("sign out is a placeholder in the tester build, and says why", async ({ page }) => {
  await page.goto("/account");
  await expect(page.getByTestId("sign-out")).toBeDisabled();
  await expect(page.getByText("the tester build has no account to leave")).toBeVisible();
  await page.getByRole("link", { name: "Albums" }).click();
  await expect(page).toHaveURL(/\/albums$/);
});
