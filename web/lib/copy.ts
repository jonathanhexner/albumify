/** Every screen word comes from web/wording/en.json (spec-122 R14). `t("album.picked", { n: 3 })`; a value that is
 * an object `{ "one": ..., "other": ... }` is a plural picked by `n`. Photo reasons come from the album service. */
import words from "@/wording/en.json";

import { ApiError } from "@/lib/errors";

type Plural = { one: string; other: string };
type Entry = string | Plural;
type Vars = Record<string, string | number>;

const table = flatten(words as Record<string, unknown>);

function flatten(node: Record<string, unknown>, prefix = ""): Map<string, Entry> {
  const out = new Map<string, Entry>();
  for (const [key, value] of Object.entries(node)) {
    const full = prefix ? `${prefix}.${key}` : key;
    if (typeof value === "string" || isPlural(value)) out.set(full, value as Entry);
    else for (const [k, v] of flatten(value as Record<string, unknown>, full)) out.set(k, v);
  }
  return out;
}

function isPlural(value: unknown): value is Plural {
  return typeof value === "object" && value !== null && "one" in value && "other" in value;
}

export function has(key: string): boolean {
  return table.has(key);
}

export function keys(): string[] {
  return [...table.keys()];
}

export function t(key: string, vars: Vars = {}): string {
  const entry = table.get(key);
  if (entry === undefined) throw new Error(`no words for ${key}`);
  const text = typeof entry === "string" ? entry : Number(vars.n) === 1 ? entry.one : entry.other;
  return text.replace(/\{(\w+)\}/g, (_, name: string) => String(vars[name] ?? `{${name}}`));
}

/** The site's words for an album-service failure; never the service's own message. */
export function forError(error: unknown): string {
  const code = error instanceof ApiError ? error.code : "unknown";
  return has(`errors.${code}`) ? t(`errors.${code}`) : t("errors.unknown");
}
