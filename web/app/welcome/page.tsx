/** The consent screen (spec-122 R3): before the first album, face grouping and the beta terms, each with its own
 * box; both are needed because the album service makes no album without them. Words from the draft
 * specs/122-public-website/legal/consent_faces.md, with the draft banner until the owner approves it. */
import Link from "next/link";
import { redirect } from "next/navigation";

import { agree } from "@/app/welcome/actions";
import { Blocks, DocSections } from "@/components/Doc";
import { DraftBanner } from "@/components/DraftBanner";
import { TesterRibbon } from "@/components/TesterRibbon";
import { t } from "@/lib/copy";
import { needsConsent, nextPath } from "@/lib/consent";
import { consentBody, consentLabels, legalDoc } from "@/lib/docs";
import { serverFeed } from "@/lib/server_feed";

export const dynamic = "force-dynamic";
export const metadata = { title: legalDoc("faces").title };

type Search = Promise<{ next?: string; missing?: string; failed?: string }>;

function Problem({ search }: { search: Awaited<Search> }) {
  if (search.failed) return <p className="warn" role="alert">{t("welcome.failed")}</p>;
  if (search.missing) return <p className="warn" role="alert">{t("welcome.needBoth")}</p>;
  return null;
}

export default async function WelcomePage({ searchParams }: { searchParams: Search }) {
  const [search, me] = await Promise.all([searchParams, serverFeed().me()]);
  const next = nextPath(search.next);
  if (!needsConsent(me)) redirect(next);
  const doc = legalDoc("faces");
  const labels = consentLabels(doc);
  return (
    <>
      <TesterRibbon />
      <main className="page narrow doc" id="main">
        <h1 className="display">{doc.title}</h1>
        <DraftBanner doc={doc} />
        <Blocks blocks={doc.intro} />
        <DocSections sections={consentBody(doc).sections} />
        <form action={agree} className="panel consent-form" data-testid="consent-form">
          <input type="hidden" name="next" value={next} />
          <label className="check"><input type="checkbox" name="faces" required /><span>{labels.faces}</span></label>
          <label className="check"><input type="checkbox" name="terms" required /><span>{labels.terms}</span></label>
          <p className="consent-links">
            <Link className="tap link" href="/privacy">{t("welcome.readPrivacy")}</Link>
            <Link className="tap link" href="/terms">{t("welcome.readTerms")}</Link>
          </p>
          <Problem search={search} />
          <div className="actions">
            <button type="submit" className="tap solid big">{t("welcome.agree")}</button>
            <Link className="tap outline big" href="/">{t("welcome.notNow")}</Link>
          </div>
        </form>
      </main>
    </>
  );
}
