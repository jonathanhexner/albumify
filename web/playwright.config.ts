// e2e for the v0 screens on the recorded albums (spec-122 T1.8, T1.9). The recorded folder lives outside git
// (D:\albumify-recorded, photos are private); without it (CI) every test skips and no server is started.
import { existsSync } from "node:fs";
import path from "node:path";

import { defineConfig } from "@playwright/test";

export const RECORDED = process.env.ALBUMIFY_RECORDED_DIR ?? "D:/albumify-recorded";
const present = existsSync(path.join(RECORDED, "api", "albums.json"));
const PORT = Number(process.env.E2E_PORT ?? 3210);

export default defineConfig({
  testDir: "tests/e2e",
  timeout: 45_000,
  fullyParallel: false,
  workers: 1,
  reporter: [["list"]],
  use: { baseURL: `http://localhost:${PORT}`, trace: "off", acceptDownloads: true },
  projects: [
    { name: "phone", use: { viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true, deviceScaleFactor: 2 } },
    { name: "desktop", use: { viewport: { width: 1400, height: 900 } } },
  ],
  webServer: present
    ? {
        command: `npx next build && npx next start -p ${PORT}`,
        url: `http://localhost:${PORT}/albums`,
        timeout: 300_000,
        reuseExistingServer: !process.env.CI,
        // a tester upload goes from queued to done in 8 s here (45 s on the tester app); its photos "go" at 1 MB/s
        env: { ALBUMIFY_FEED: "recorded", ALBUMIFY_RECORDED_DIR: RECORDED, ALBUMIFY_IMAGES: "local", ALBUMIFY_SIM_SECONDS: "8", ALBUMIFY_SIM_MBPS: "1" },
      }
    : undefined,
});
