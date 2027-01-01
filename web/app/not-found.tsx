import Link from "next/link";

import { t } from "@/lib/copy";

export default function NotFound() {
  return (
    <main className="problem">
      <p>{t("errors.not_found")}</p>
      <Link className="tap solid" href="/albums">{t("errors.home")}</Link>
    </main>
  );
}
