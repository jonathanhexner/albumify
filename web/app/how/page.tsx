/** How it works (spec-122 R2): the steps a trip goes through, each one something the service does today
 * (claims checked in specs/122-public-website/legal/facts.md and the album service's config). */
import Link from "next/link";

import { DocSections } from "@/components/Doc";
import { Icon } from "@/components/Icon";
import { t, tree } from "@/lib/copy";
import type { DocSection } from "@/lib/docs";

export const metadata = { title: t("how.title") };

export default function HowPage() {
  return (
    <main className="page narrow doc" id="main">
      <Link className="tap back-link" href="/"><Icon name="back" />{t("site.home")}</Link>
      <h1 className="display">{t("how.title")}</h1>
      <p className="lede">{t("how.lede")}</p>
      <DocSections sections={tree<DocSection[]>("how.sections")} />
      <p><Link className="tap solid big" href="/albums" prefetch={false}>{t("site.openApp")}</Link></p>
    </main>
  );
}
