/** One legal text as a page: title, the draft banner until approved, the text (spec-122 R2; owner decision 38). */
import Link from "next/link";

import { Blocks, DocSections } from "@/components/Doc";
import { DraftBanner } from "@/components/DraftBanner";
import { Icon } from "@/components/Icon";
import { t } from "@/lib/copy";
import type { LegalDoc } from "@/lib/docs";

export function LegalPage({ doc }: { doc: LegalDoc }) {
  return (
    <main className="page narrow doc" id="main">
      <Link className="tap back-link" href="/"><Icon name="back" />{t("site.home")}</Link>
      <h1 className="display">{doc.title}</h1>
      <DraftBanner doc={doc} />
      <div className="lede-block"><Blocks blocks={doc.intro} /></div>
      <DocSections sections={doc.sections} />
    </main>
  );
}
