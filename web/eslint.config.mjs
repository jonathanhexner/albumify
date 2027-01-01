// TypeScript lint for web/ (spec-122 T1.11): Next's rules plus a hard complexity limit of 10 per function,
// matching the review gate's Python limit (spec-126).
import next from "eslint-config-next/core-web-vitals";
import nextTs from "eslint-config-next/typescript";

const config = [
  ...next,
  ...nextTs,
  {
    rules: {
      complexity: ["error", { max: 10 }],
      "max-depth": ["error", 3],
      "max-params": ["warn", 4],
      // photos are signed storage links loaded as-is (R1: never through Vercel's image service)
      "@next/next/no-img-element": "off",
    },
  },
  { ignores: [".next/**", "node_modules/**", ".tester-data/**", "playwright-report/**", "test-results/**", "next-env.d.ts"] },
];

export default config;
