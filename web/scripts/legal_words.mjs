// The legal pages' words (spec-122 R2, R14; owner decision 38). The owner approves the drafts in
// specs/122-public-website/legal/*.md; this copies the site part of each (between the "site text" markers) into
// web/wording/en.json under "legal", so the site shows exactly the approved words and nothing else.
//
//   node scripts/legal_words.mjs           write the "legal" section of wording/en.json
//   node scripts/legal_words.mjs --check   exit 1 if wording/en.json differs from the drafts
//
// A draft's second line is "Status: draft" or "Status: approved <date>"; the site shows a "Draft, not approved"
// banner until it says approved. Markdown kept to three forms: "## heading", a paragraph line, "- item".
import { readFileSync, writeFileSync } from "node:fs";
import path from "node:path";

const WEB = path.resolve(import.meta.dirname, "..");
export const LEGAL_DIR = path.resolve(WEB, "..", "specs", "122-public-website", "legal");
export const WORDING = path.join(WEB, "wording", "en.json");
/** site key -> draft file */
export const DRAFTS = { privacy: "privacy.md", terms: "terms_beta.md", faces: "consent_faces.md" };

const START = "<!-- site text starts -->";
const END = "<!-- site text ends -->";

function header(lines) {
  const title = (lines[0] ?? "").replace(/^#\s+/, "");
  const status = ((lines[1] ?? "").match(/^Status:\s*(.+)$/) ?? [])[1];
  if (!lines[0]?.startsWith("# ") || !status) throw new Error("a draft starts with '# Title' then 'Status: ...'");
  return { title, status: status.trim() };
}

/** Lines of the site part -> blocks: { p } for a paragraph line, { ul: [...] } for a run of "- " items. */
function blocks(lines) {
  const out = [];
  for (const line of lines) {
    if (line.startsWith("- ")) {
      const last = out.at(-1);
      if (last?.ul) last.ul.push(line.slice(2).trim());
      else out.push({ ul: [line.slice(2).trim()] });
    } else if (line.trim()) out.push({ p: line.trim() });
  }
  return out;
}

/** One draft's text -> { title, status, intro, sections: [{ heading, blocks }] }. */
export function parseDraft(text) {
  const lines = text.replace(/\r\n/g, "\n").split("\n");
  const { title, status } = header(lines);
  const from = lines.indexOf(START);
  const to = lines.indexOf(END);
  if (from < 0 || to < from) throw new Error(`a draft marks its site text with ${START} ... ${END}`);
  const body = lines.slice(from + 1, to);
  const heads = body.flatMap((line, i) => (line.startsWith("## ") ? [i] : []));
  const intro = blocks(body.slice(0, heads[0] ?? body.length));
  const sections = heads.map((at, k) => ({
    heading: body[at].slice(3).trim(),
    blocks: blocks(body.slice(at + 1, heads[k + 1] ?? body.length)),
  }));
  return { title, status, intro, sections };
}

export function legalWords(dir = LEGAL_DIR) {
  return Object.fromEntries(
    Object.entries(DRAFTS).map(([key, file]) => [key, parseDraft(readFileSync(path.join(dir, file), "utf-8"))]),
  );
}

/** wording/en.json with its "legal" section replaced from the drafts (the rest unchanged, key order kept). */
export function withLegal(wordingText, dir = LEGAL_DIR) {
  const words = JSON.parse(wordingText);
  const legal = { ...(words.legal ?? {}), ...legalWords(dir) };
  return `${JSON.stringify({ ...words, legal }, null, 2)}\n`;
}

function main(argv) {
  const current = readFileSync(WORDING, "utf-8");
  const wanted = withLegal(current);
  if (argv.includes("--check")) {
    if (current.replace(/\r\n/g, "\n") !== wanted) {
      console.error("wording/en.json 'legal' is out of date: run node scripts/legal_words.mjs");
      process.exit(1);
    }
    console.log("legal words up to date");
    return;
  }
  writeFileSync(WORDING, wanted);
  console.log(`wrote legal words for ${Object.keys(DRAFTS).join(", ")}`);
}

if (process.argv[1] && path.resolve(process.argv[1]) === path.resolve(import.meta.filename)) main(process.argv.slice(2));
