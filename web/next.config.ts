import type { NextConfig } from "next";
import { securityHeaders, shareHeaders } from "./lib/headers";

// R1: security headers on every answer; no Vercel image service (photos load straight from storage);
// the recorded bodies (web/.tester-data, git-ignored, written by scripts/predeploy.mjs) ship with the server code.
const config: NextConfig = {
  poweredByHeader: false,
  images: { unoptimized: true },
  outputFileTracingIncludes: { "/**": ["./.tester-data/**/*.json"] },
  async headers() {
    return [
      { source: "/:path*", headers: securityHeaders(process.env.NODE_ENV === "development") },
      // spec-123 R7: a share link's page and routes are never indexed or cached
      { source: "/s", headers: shareHeaders() },
      { source: "/s/:path*", headers: shareHeaders() },
    ];
  },
};

export default config;
