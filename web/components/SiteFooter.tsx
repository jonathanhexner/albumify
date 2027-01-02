/** The footer on every page (spec-122 R2): the privacy page is one tap away wherever you are. */
import Link from "next/link";

import { t } from "@/lib/copy";

const LINKS = [
  { href: "/", key: "site.home" },
  { href: "/how", key: "site.how" },
  { href: "/privacy", key: "site.privacy" },
  { href: "/terms", key: "site.terms" },
] as const;

export function SiteFooter() {
  return (
    <footer className="site-footer">
      <nav aria-label={t("site.footer")}>
        <ul>
          {LINKS.map((link) => (
            <li key={link.href}><Link className="tap link" href={link.href}>{t(link.key)}</Link></li>
          ))}
        </ul>
      </nav>
      <p className="muted small">{t("site.name")} · {t("landing.eyebrow")}</p>
    </footer>
  );
}
