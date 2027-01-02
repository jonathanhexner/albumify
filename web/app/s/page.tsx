/** A share link's page (spec-123 R11, R7, R12): `/s#<token>`. Opens signed out; never indexed, no referrer. The page
 * itself holds nothing private: the album loads in the browser from the token after the `#` (SharedAlbum), through
 * this site's sealed share routes, never the signed-in client. */
import type { Metadata } from "next";
import Link from "next/link";

import { SharedAlbum, type ViewerWords } from "@/components/SharedAlbum";
import { t } from "@/lib/copy";
import { gridWords } from "@/lib/view_words";

export const metadata: Metadata = {
  title: t("share.viewer.title"),
  robots: { index: false, follow: false, nocache: true, googleBot: { index: false, follow: false } },
  referrer: "no-referrer",
};

function words(): ViewerWords {
  return {
    eyebrow: t("share.viewer.eyebrow"),
    summaryOne: t("share.viewer.summary", { n: 1 }),
    summaryMany: t("share.viewer.summary", { n: "{n}" }),
    note: t("share.viewer.note"),
    people: t("share.viewer.people"),
    loading: t("share.viewer.loading"),
    off: t("share.viewer.off"),
    offHint: t("share.viewer.offHint"),
    busy: t("share.viewer.busy"),
    failed: t("share.viewer.failed"),
    retry: t("share.viewer.retry"),
    grid: gridWords(),
  };
}

export default function SharedPage() {
  return (
    <main className="page shared-page" id="main" data-testid="shared-page">
      <SharedAlbum words={words()} />
      <p className="about"><Link className="tap link" href="/how">{t("share.viewer.about")}</Link></p>
    </main>
  );
}
