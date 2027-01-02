// Upload on the recorded feed (spec-122 R4, T3.2): limits first, a reason per refused file, the cost line before
// anything counts, names and sizes listed, a trip name from the photos' dates, a blocker that sends nothing, and
// resume after a reload with only the missing photos sent. The tester build plays the send (photos stay here).
import { ABSENT, PRESENT, expect, photos, photosOnDisk, pickFiles, resetTester, test } from "./recorded";

test.skip(!PRESENT, ABSENT);
test.beforeEach(async ({ request }) => resetTester(request));

test("the screen says the limits and this month's usage before anything is picked", async ({ page }) => {
  await page.goto("/upload");
  await expect(page.getByTestId("dropzone")).toContainText("Up to 1,000 photos, 25 MB each");
  await expect(page.getByTestId("dropzone")).toContainText("This month: 0 of 3 albums");
  await expect(page.getByText("your photos stay on this device")).toBeVisible();   // tester build says so
});

test("refused files each say why; the rest go at once with the cost line, names and sizes", async ({ page }) => {
  await page.goto("/upload");
  const files = [
    ...photos(5, 300_000),
    { name: "notes.txt", mimeType: "text/plain", buffer: Buffer.from("hi"), lastModified: 0 },
    { name: "empty.jpg", mimeType: "image/jpeg", buffer: Buffer.alloc(0), lastModified: 0 },
  ];   // a file picked twice is refused too (same name, size and date: uploader.test.ts; picked files here get new dates)
  await pickFiles(page, () => page.getByTestId("choose").click(), files);
  const ticket = page.getByTestId("ticket");
  await expect(ticket.locator("h2")).toHaveText("5 photos ready");
  await expect(page.getByTestId("cost")).toHaveText("Uses 1 of the 3 albums and 5 of the 3,000 photos you have left this month.");
  await expect(ticket).toContainText("Nothing counts until every photo is sent");
  const refused = page.getByTestId("refused").locator("li");
  await expect(refused).toHaveText([/notes\.txt.*Not a photo we can read/, /empty\.jpg.*empty/]);
  await ticket.getByText("Show all 5 photos").click();
  await expect(ticket.locator(".files li")).toHaveCount(5);
  await expect(ticket.locator(".files li").first()).toContainText("293 KB");
  await expect(ticket.getByLabel("Trip name")).not.toHaveValue("");
  await expect(page.getByTestId("sending")).toContainText(/Sending \d of 5/);
  await expect(page).toHaveURL(/\/albums\/sim-/, { timeout: 30_000 });
});

test("a monthly limit blocks the upload and nothing is sent", async ({ page }) => {
  // use the month's 3 albums, then try a fourth
  for (let i = 0; i < 3; i += 1) {
    await page.goto("/upload");
    await pickFiles(page, () => page.getByTestId("choose").click(), photos(1, 1000, `M${i}_`));
    await expect(page).toHaveURL(/\/albums\/sim-/, { timeout: 30_000 });
  }
  await page.goto("/upload");
  await pickFiles(page, () => page.getByTestId("choose").click(), photos(2, 1000, "X_"));
  await expect(page.getByTestId("blocked")).toContainText("You've made this month's 3 albums. You can make more from 1 Feb 2027.");
  await expect(page.getByTestId("sending")).toHaveCount(0);
});

test("after a reload it asks for the same photos and sends only the missing ones", async ({ page }) => {
  test.setTimeout(90_000);
  const files = photosOnDisk(12, 1_500_000, "resume");   // 1.5 MB each at the e2e's pretend 1 MB/s
  await page.goto("/upload");
  await pickFiles(page, () => page.getByTestId("choose").click(), files);
  await expect(page.getByTestId("sending")).toContainText(/Sending [4-9] of 12/, { timeout: 20_000 });
  await page.reload();
  const resume = page.getByTestId("resume");
  await expect(resume).toContainText(/[4-9]\d* of 12 photos .* were sent/);
  const sentBefore = Number((await resume.textContent())!.match(/(\d+) of 12/)![1]);
  await pickFiles(page, () => resume.getByTestId("choose").click(), files.slice(0, 6));   // only some picked again
  await expect(page.getByTestId("resume")).toContainText(/weren't among the ones you chose|wasn't among/, { timeout: 30_000 });
  await pickFiles(page, () => page.getByTestId("resume").getByTestId("choose").click(), files);
  await expect(page).toHaveURL(/\/albums\/sim-/, { timeout: 40_000 });
  await expect(page.getByTestId("received")).toHaveText("12 photos received");
  expect(sentBefore).toBeGreaterThanOrEqual(4);
});

test("cancel while sending counts nothing", async ({ page }) => {
  await page.goto("/upload");
  await pickFiles(page, () => page.getByTestId("choose").click(), photos(8, 1_500_000, "C_"));
  await page.getByRole("button", { name: "Cancel" }).click();
  await expect(page.getByText("Cancelled. Nothing was counted.")).toBeVisible();
  await page.goto("/albums");
  await expect(page.getByTestId("usage")).toContainText("0 of 3 albums");
});
