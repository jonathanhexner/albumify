/** Security headers for every answer (spec-122 R1). Photos come from private storage (R2 signed links) or, in
 * development and tests, from this site; nothing else may load, frame the site or read the referrer. */
export interface Header {
  key: string;
  value: string;
}

const CLERK = "https://*.clerk.accounts.dev https://clerk.albumify.app";
const STORAGE = "https://*.r2.cloudflarestorage.com";

export function contentPolicy(dev: boolean): string {
  const script = ["'self'", "'unsafe-inline'", CLERK, dev ? "'unsafe-eval'" : ""].filter(Boolean).join(" ");
  return [
    "default-src 'self'",
    `script-src ${script}`,
    "style-src 'self' 'unsafe-inline'",
    `img-src 'self' blob: ${STORAGE} https://img.clerk.com`,
    "font-src 'self'",
    `connect-src 'self' ${CLERK} ${STORAGE}`,
    `frame-src ${CLERK}`,
    "frame-ancestors 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "object-src 'none'",
  ].join("; ");
}

export function securityHeaders(dev: boolean): Header[] {
  return [
    { key: "Content-Security-Policy", value: contentPolicy(dev) },
    { key: "Referrer-Policy", value: "no-referrer" },
    { key: "X-Content-Type-Options", value: "nosniff" },
    { key: "X-Frame-Options", value: "DENY" },
    { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=(), browsing-topics=()" },
    { key: "Strict-Transport-Security", value: "max-age=63072000; includeSubDomains" },
  ];
}

/** spec-123 R7: on a share link's page and routes, on top of the headers above: not indexed, not cached. */
export function shareHeaders(): Header[] {
  return [
    { key: "X-Robots-Tag", value: "noindex, nofollow" },
    { key: "Cache-Control", value: "no-store, max-age=0" },
  ];
}
