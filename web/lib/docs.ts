/** Structured text pages (spec-122 R2): the legal drafts (privacy, beta terms, face-grouping consent), copied from
 * specs/122-public-website/legal/*.md into web/wording/en.json by scripts/legal_words.mjs, and How it works. A
 * legal text shows "Draft, not approved" until its draft says `Status: approved <date>` (owner decision 38). */
import { tree } from "@/lib/copy";

export type Block = { p: string } | { ul: string[] };

export interface DocSection {
  heading: string;
  blocks: Block[];
}

export interface LegalDoc {
  title: string;
  /** "draft" or "approved <date>", from the draft's second line */
  status: string;
  intro: Block[];
  sections: DocSection[];
}

export type LegalName = "privacy" | "terms" | "faces";

export function legalDoc(name: LegalName): LegalDoc {
  return tree<LegalDoc>(`legal.${name}`);
}

/** The approval date, or null while the text is a draft (anything but "approved <date>" counts as a draft). */
export function approvedOn(doc: Pick<LegalDoc, "status">): string | null {
  const match = doc.status.match(/^approved\s+(\S.*)$/i);
  return match ? match[1].trim() : null;
}

/** The two checkbox labels of the consent screen: the items of the face-consent text's last section. */
export function consentLabels(doc: LegalDoc): { faces: string; terms: string } {
  const last = doc.sections.at(-1)?.blocks.find((b): b is { ul: string[] } => "ul" in b);
  if (!last || last.ul.length !== 2) throw new Error("the consent text ends with a list of exactly two agreements");
  return { faces: last.ul[0], terms: last.ul[1] };
}

/** The consent text without its closing list (that list is the checkboxes). */
export function consentBody(doc: LegalDoc): LegalDoc {
  return { ...doc, sections: doc.sections.slice(0, -1) };
}
