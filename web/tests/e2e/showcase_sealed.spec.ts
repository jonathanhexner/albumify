// Example albums (spec-122 R13): open signed out, read-only, from their own source. The page offers no way into
// an album's people, left out, menu or save, and its requests never touch the albums routes. An unknown or
// crafted example name is a plain 404. (The tester build's stand-in example is a recorded trip.)
import { ABSENT, PRESENT, expect, test } from "./recorded";

test.skip(!PRESENT, ABSENT);

test("an example opens read-only: the picks with their reasons, nothing else", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("link", { name: "Open the example album Budapest" }).click();
  await expect(page).toHaveURL(/\/showcase\/budapest$/);
  // a fresh load of the example, watched from the start: nothing it asks for is an album route
  const asked: string[] = [];
  page.on("request", (r) => asked.push(new URL(r.url()).pathname));
  await page.reload();
  await page.waitForLoadState("networkidle");
  const main = page.getByTestId("showcase");
  await expect(main.getByRole("heading", { level: 1 })).toHaveText("Budapest");
  await expect(main.getByText("Example album")).toBeVisible();
  await expect(main.getByText(/An example, read-only/)).toBeVisible();
  const tiles = main.locator(".showcase-grid li");
  expect(await tiles.count()).toBeGreaterThan(5);
  await expect(tiles.first().locator("figcaption")).not.toBeEmpty();
  // read-only: no buttons, no links into albums, people, left out or save
  await expect(main.getByRole("button")).toHaveCount(0);
  const hrefs = await main.locator("a").evaluateAll((as) => as.map((a) => a.getAttribute("href")));
  expect(hrefs).toEqual(["/"]);
  expect(asked.filter((p) => p.startsWith("/albums") || p.startsWith("/account") || p.startsWith("/upload"))).toEqual([]);
});

test("an unknown or crafted example name is not found", async ({ page }) => {
  for (const slug of ["nope", "germany", "..%2Fapi", "BUDAPEST"]) {
    const response = await page.goto(`/showcase/${slug}`);
    expect(response?.status(), slug).toBe(404);
  }
});
