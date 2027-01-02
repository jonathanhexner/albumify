import { t } from "@/lib/copy";
import { feedKind } from "@/lib/feed";

/** A thin line saying this is the tester build on recorded albums (shown only with the recorded feed). */
export function TesterRibbon() {
  if (feedKind(process.env) !== "recorded") return null;
  return (
    <div className="ribbon">
      <span>{t("site.tester")}</span>
      <form action="/tester/reset" method="post">
        <button type="submit" className="ribbon-reset">{t("site.testerReset")}</button>
      </form>
    </div>
  );
}
