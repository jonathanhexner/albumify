/** "Draft, not approved" over a legal text until the owner approves it (owner decision 38); gone once its draft in
 * specs/122-public-website/legal/ says `Status: approved <date>`. */
import { t } from "@/lib/copy";
import { approvedOn, type LegalDoc } from "@/lib/docs";

export function DraftBanner({ doc }: { doc: Pick<LegalDoc, "status"> }) {
  const approved = approvedOn(doc);
  if (approved) return <p className="muted small">{t("legal.approved", { date: approved })}</p>;
  return (
    <div className="draft-banner" role="note" data-testid="draft-banner">
      <strong>{t("legal.banner")}</strong>
      <span>{t("legal.bannerBody")}</span>
    </div>
  );
}
