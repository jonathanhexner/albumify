// Private tester app deploy helper (spec-122 T1.10; owner decisions 30 and 39). Nothing here prints a secret.
//
//   node scripts/predeploy.mjs check     the Vercel project is behind Vercel's login on every address (else exit 1)
//   node scripts/predeploy.mjs data      recorded album bodies (JSON only) -> web/.tester-data/ (git-ignored)
//   node scripts/predeploy.mjs images    recorded images -> private R2 prefix tester/recorded/ (only the missing ones)
//   node scripts/predeploy.mjs env       R2 keys + feed switches set on the Vercel project (values never printed)
//   node scripts/predeploy.mjs verify    unauthenticated requests to every deployment URL and domain: 401 or login
//   node scripts/predeploy.mjs           check, data, images, env (what runs before `vercel deploy --prod`)
//
// Inputs: ALBUMIFY_RECORDED_DIR (default D:/albumify-recorded, read-only), ALBUMIFY_ENV_FILE (default
// D:/sim-bench/.env, the R2_* keys), VERCEL_PROJECT (default albumify-tester).
import { execFileSync, spawnSync } from "node:child_process";
import { copyFileSync, existsSync, mkdirSync, readFileSync, readdirSync, rmSync } from "node:fs";
import path from "node:path";

import { AwsClient } from "aws4fetch";

const RECORDED = process.env.ALBUMIFY_RECORDED_DIR ?? "D:/albumify-recorded";
const ENV_FILE = process.env.ALBUMIFY_ENV_FILE ?? "D:/sim-bench/.env";
const PROJECT = process.env.VERCEL_PROJECT ?? "albumify-tester";
const OUT = path.resolve(import.meta.dirname, "..", ".tester-data");
const PREFIX = "tester/recorded/";
const R2_VARS = ["R2_ACCOUNT_ID", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_BUCKET"];
// "all" only: the probe deploy of 2027-01-01 showed "all_except_custom_domains" leaves <project>.vercel.app open
const PROTECTED = new Set(["all"]);
const VERCEL = process.platform === "win32" ? "vercel.cmd" : "vercel";

function vercelApi(endpoint, query = []) {
  const args = ["api", endpoint, "--raw", ...query.flatMap((q) => ["-q", q])];   // -q: no shell metacharacters
  const out = execFileSync(VERCEL, args, { encoding: "utf-8", shell: process.platform === "win32" });
  return JSON.parse(out);
}

/** Trips to ship: every album in api/albums.json whose trip folder is complete (api/checks.json says ok). A trip
 * still being exported (Slovakia and Germany arrive later in the same layout) is left for the next deploy. */
function trips() {
  const read = (rel) => JSON.parse(readFileSync(path.join(RECORDED, rel), "utf-8"));
  const checks = read("api/checks.json").trips ?? {};
  const byRun = new Map(Object.entries(checks).map(([trip, c]) => [c.run_id, trip]));
  return read("api/albums.json")
    .map((a) => byRun.get(a.job_id) ?? (a.name ?? "").toLowerCase())
    .filter((t) => t && checks[t]?.ok === true && existsSync(path.join(RECORDED, t, "api", "album.json")));
}

/** Why the project is not private, or [] when every address needs a Vercel login. */
function privacyProblems(project) {
  const type = project.ssoProtection?.deploymentType ?? "off";
  const bypass = Object.keys(project.protectionBypass ?? {}).length;   // a bypass secret skips the login
  return [
    PROTECTED.has(type) ? null : `Vercel Authentication is "${type}", not "all"`,
    bypass ? `${bypass} protection-bypass secret(s) on the project; revoke them first` : null,
  ].filter(Boolean);
}

async function check() {
  const project = vercelApi(`/v9/projects/${PROJECT}`);
  const domains = (vercelApi(`/v9/projects/${PROJECT}/domains`).domains ?? []).map((d) => d.name);
  console.log(`protection: Vercel Authentication = ${project.ssoProtection?.deploymentType ?? "off"}; domains: ${domains.join(", ")}`);
  const problems = privacyProblems(project);
  if (problems.length) {
    console.error(`NOT PRIVATE: ${problems.join("; ")}`);
    process.exit(1);
  }
  console.log("private: every address of the project needs a Vercel login");
}

function data() {
  rmSync(OUT, { recursive: true, force: true });
  const copy = (rel) => {
    mkdirSync(path.dirname(path.join(OUT, rel)), { recursive: true });
    copyFileSync(path.join(RECORDED, rel), path.join(OUT, rel));
  };
  for (const f of ["albums.json", "me.json", "checks.json"]) copy(`api/${f}`);
  for (const trip of trips()) {
    for (const f of readdirSync(path.join(RECORDED, trip, "api")).filter((n) => n.endsWith(".json"))) copy(`${trip}/api/${f}`);
  }
  console.log(`data: ${trips().join(", ")} -> ${OUT}`);
}

function readEnvFile() {
  const values = {};
  for (const line of readFileSync(ENV_FILE, "utf-8").split(/\r?\n/)) {
    const m = line.match(/^\s*([A-Z0-9_]+)\s*=\s*(.*)\s*$/);
    if (m && R2_VARS.includes(m[1])) values[m[1]] = m[2].replace(/^["']|["']$/g, "");
  }
  const missing = R2_VARS.filter((v) => !values[v]);
  if (missing.length) throw new Error(`missing in ${ENV_FILE}: ${missing.join(", ")}`);
  return values;
}

function imageFiles() {
  const files = [];
  for (const trip of trips()) {
    for (const kind of ["display", "view", "faces"]) {
      const dir = path.join(RECORDED, trip, "img", kind);
      if (!existsSync(dir)) continue;
      for (const name of readdirSync(dir).filter((n) => n.endsWith(".jpg"))) files.push(`${trip}/img/${kind}/${name}`);
    }
  }
  return files;
}

async function uploadOne(r2, base, rel) {
  const url = `${base}/${PREFIX}${rel}`;
  const head = await r2.fetch(url, { method: "HEAD" });
  if (head.ok) return "kept";
  const body = readFileSync(path.join(RECORDED, rel));
  const put = await r2.fetch(url, { method: "PUT", body, headers: { "Content-Type": "image/jpeg" } });
  if (!put.ok) throw new Error(`upload ${rel}: HTTP ${put.status}`);
  return "sent";
}

async function images() {
  const env = readEnvFile();
  const r2 = new AwsClient({ accessKeyId: env.R2_ACCESS_KEY_ID, secretAccessKey: env.R2_SECRET_ACCESS_KEY, service: "s3", region: "auto" });
  const base = `https://${env.R2_ACCOUNT_ID}.r2.cloudflarestorage.com/${env.R2_BUCKET}`;
  const queue = imageFiles();
  const counts = { sent: 0, kept: 0 };
  const worker = async () => {
    for (let rel = queue.shift(); rel; rel = queue.shift()) counts[await uploadOne(r2, base, rel)] += 1;
  };
  await Promise.all(Array.from({ length: 8 }, worker));
  console.log(`images: ${counts.sent} uploaded, ${counts.kept} already there, under the private prefix ${PREFIX}`);
}

function setVar(name, value, sensitive) {
  const args = ["env", "add", name, "production", "--force", sensitive ? "--sensitive" : "--no-sensitive"];
  const run = spawnSync(VERCEL, args, { input: value, encoding: "utf-8", shell: process.platform === "win32" });
  if (run.status !== 0) throw new Error(`vercel env add ${name} failed (exit ${run.status})`);
  console.log(`env: ${name} set${sensitive ? " (secret)" : ""}`);
}

function env() {
  const secrets = readEnvFile();
  for (const name of R2_VARS) setVar(name, secrets[name], name !== "R2_BUCKET" && name !== "R2_ACCOUNT_ID");
  setVar("ALBUMIFY_FEED", "recorded", false);
  setVar("ALBUMIFY_IMAGES", "r2", false);
}

async function answer(url) {
  const res = await fetch(url, { redirect: "manual" });
  const where = res.headers.get("location") ?? "";
  const login = res.status === 401 || ([302, 303, 307, 308].includes(res.status) && /vercel\.com\/(login|sso)/.test(where));
  return { url, status: res.status, login };
}

async function verify() {
  const project = vercelApi(`/v9/projects/${PROJECT}`);
  const deployments = vercelApi("/v6/deployments", [`projectId=${project.id}`, "limit=100"]).deployments ?? [];
  const domains = (vercelApi(`/v9/projects/${PROJECT}/domains`).domains ?? []).map((d) => d.name);
  const aliases = project.targets?.production?.alias ?? [];
  const hosts = new Set([...domains, ...aliases, ...deployments.map((d) => d.url)]);
  const urls = [...hosts].map((u) => `https://${u}/albums`);
  const results = await Promise.all(urls.map(answer));
  for (const r of results) console.log(`${r.login ? "PRIVATE" : "OPEN   "} ${r.status} ${r.url}`);
  if (results.some((r) => !r.login)) {
    console.error("an address answers without the Vercel login");
    process.exit(1);
  }
  console.log(`verify: ${results.length} addresses, all behind the Vercel login`);
}

const STEPS = { check, data, images, env, verify };
const wanted = process.argv.slice(2);
for (const step of wanted.length ? wanted : ["check", "data", "images", "env"]) {
  if (!STEPS[step]) throw new Error(`unknown step ${step}`);
  await STEPS[step]();
}
