// Types for scripts/legal_words.mjs (a plain ESM script so it also runs as a CLI with node).
export const LEGAL_DIR: string;
export const WORDING: string;
export const DRAFTS: Record<"privacy" | "terms" | "faces", string>;
export interface ParsedDraft {
  title: string;
  status: string;
  intro: ({ p: string } | { ul: string[] })[];
  sections: { heading: string; blocks: ({ p: string } | { ul: string[] })[] }[];
}
export function parseDraft(text: string): ParsedDraft;
export function legalWords(dir?: string): Record<string, ParsedDraft>;
export function withLegal(wordingText: string, dir?: string): string;
