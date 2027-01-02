// Consent (spec-122 R3): the consent screen asks for face grouping and the beta terms before Albums or Upload open,
// records both with their dates, and Account can withdraw face grouping. In the tester build the recorded account
// starts agreed; withdrawing it on Account is how the screen is reached (Start over brings it back).
import { ABSENT, PRESENT, expect, resetTester, test } from "./recorded";

test.skip(!PRESENT, ABSENT);

test.beforeEach(async ({ request }) => {
  await resetTester(request);
});

test("withdraw on Account, then Albums and Upload ask first; both boxes are needed; agreeing opens where you were going", async ({ page }) => {
  await page.goto("/account");
  const faces = page.getByTestId("account-faces");
  await expect(faces).toContainText(/On since/);
  await expect(faces).toContainText(/Beta terms agreed on/);
  // the note says what happens today, neutrally (the owner's decision about existing albums is pending)
  await expect(faces).toContainText("Today, withdrawing stops new albums until you agree again.");
  await faces.getByRole("button", { name: "Withdraw face grouping" }).click();
  await expect(page).toHaveURL(/\/account\?withdrawn=1$/);
  await expect(faces).toContainText("Face grouping is off.");
  await expect(faces).toContainText(/Off\. You can't make a new album/);
  await expect(faces).toContainText(/Beta terms agreed on/);   // the terms stay agreed

  for (const url of ["/albums", "/upload"]) {
    await page.goto(url);
    await expect(page, url).toHaveURL(new RegExp(`/welcome\\?next=${encodeURIComponent(url)}`));
  }
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Before your first album");
  await expect(page.getByTestId("draft-banner")).toBeVisible();
  await expect(page.getByRole("link", { name: "Read the privacy page" })).toHaveAttribute("href", "/privacy");
  await expect(page.getByRole("link", { name: "Read the beta terms" })).toHaveAttribute("href", "/terms");

  const form = page.getByTestId("consent-form");
  const facesBox = form.getByRole("checkbox", { name: /I agree to face grouping/ });
  const termsBox = form.getByRole("checkbox", { name: /accept the beta terms/ });
  await facesBox.check();
  await form.getByRole("button", { name: "Agree and continue" }).click();
  await expect(page).toHaveURL(/\/welcome/);   // the browser will not send it with one box
  expect(await termsBox.evaluate((el: HTMLInputElement) => el.validity.valueMissing)).toBe(true);

  await termsBox.check();
  await form.getByRole("button", { name: "Agree and continue" }).click();
  await expect(page).toHaveURL(/\/upload$/);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("New album");

  await page.goto("/account");
  await expect(page.getByTestId("account-faces")).toContainText(/On since/);
  await expect(page.getByRole("button", { name: "Withdraw face grouping" })).toBeVisible();
});

test("the server checks both boxes too: a form sent without one comes back asking for both", async ({ page }) => {
  await page.goto("/account");
  await page.getByRole("button", { name: "Withdraw face grouping" }).click();
  await page.goto("/welcome?next=%2Falbums");
  await page.evaluate(() => document.querySelectorAll("input[type=checkbox]").forEach((el) => el.removeAttribute("required")));
  await page.getByRole("checkbox", { name: /I agree to face grouping/ }).check();
  await page.getByRole("button", { name: "Agree and continue" }).click();
  await expect(page).toHaveURL(/\/welcome\?missing=1/);
  await expect(page.locator(".warn[role=alert]")).toHaveText("Tick both boxes to continue.");
  await page.goto("/albums");
  await expect(page).toHaveURL(/\/welcome/);   // nothing was recorded
});

test("an account that has agreed never sees the consent screen", async ({ page }) => {
  await page.goto("/welcome?next=%2Fupload");
  await expect(page).toHaveURL(/\/upload$/);
  await page.goto("/welcome?next=https%3A%2F%2Fevil.example");
  await expect(page).toHaveURL(/\/albums$/);   // never sent to another address
});

test("Not now goes back to the landing page", async ({ page }) => {
  await page.goto("/account");
  await page.getByRole("button", { name: "Withdraw face grouping" }).click();
  await page.goto("/albums");
  await page.getByRole("link", { name: "Not now" }).click();
  await expect(page).toHaveURL(/\/$/);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("The best photos of your trip, picked for you.");
});
