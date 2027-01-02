/** A text page's body from web/wording/en.json (spec-122 R2, R14): paragraphs and lists under numbered headings.
 * Plain text only: the words are rendered as text, never as HTML. */
import type { Block, DocSection } from "@/lib/docs";

function BlockView({ block }: { block: Block }) {
  if ("ul" in block) {
    return <ul>{block.ul.map((item) => <li key={item}>{item}</li>)}</ul>;
  }
  return <p>{block.p}</p>;
}

export function Blocks({ blocks }: { blocks: Block[] }) {
  return <>{blocks.map((block, i) => <BlockView key={i} block={block} />)}</>;
}

export function DocSections({ sections }: { sections: DocSection[] }) {
  return (
    <>
      {sections.map((section) => (
        <section key={section.heading} className="doc-section" aria-labelledby={slug(section.heading)}>
          <h2 id={slug(section.heading)} className="display">{section.heading}</h2>
          <Blocks blocks={section.blocks} />
        </section>
      ))}
    </>
  );
}

function slug(heading: string): string {
  return `s-${heading.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "")}`;
}
