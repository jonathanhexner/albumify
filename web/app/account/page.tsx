/** Account (spec-122 R12, basics): this month's usage in the same numbers as every screen, the developer view
 * switch, face grouping as recorded with its withdraw button (R3), and sign out (a placeholder until sign-in is
 * switched on). */
import { cookies } from "next/headers";
import Link from "next/link";

import { withdrawFaces } from "@/app/account/actions";
import { DevSwitch } from "@/components/DevSwitch";
import { Icon } from "@/components/Icon";
import { clerkEnabled } from "@/components/SignIn";
import { TesterRibbon } from "@/components/TesterRibbon";
import { t } from "@/lib/copy";
import { DEV_COOKIE, devViewOn } from "@/lib/dev_view";
import { count, formatDay } from "@/lib/numbers";
import { serverFeed } from "@/lib/server_feed";
import type { Me, Usage } from "@/lib/types";

export const dynamic = "force-dynamic";
export const metadata = { title: t("account.title") };

function Meter({ label, used, limit }: { label: string; used: number; limit: number }) {
  const share = limit ? Math.min(1, used / limit) : 0;
  return (
    <div className="meter">
      <div className="meter-head">
        <span>{label}</span>
        <span className="meter-num">{t("usage.of", { used: count(used), limit: count(limit) })}</span>
      </div>
      <div className="bar" role="meter" aria-label={label} aria-valuemin={0} aria-valuemax={limit} aria-valuenow={used}>
        <span style={{ width: `${Math.round(share * 100)}%` }} />
      </div>
    </div>
  );
}

function UsageCard({ usage }: { usage: Usage }) {
  return (
    <section className="panel" aria-labelledby="usage-title" data-testid="account-usage">
      <h2 id="usage-title" className="display">{t("account.usage")}</h2>
      <Meter label={t("usage.albums")} used={usage.albums_used} limit={usage.albums_limit} />
      <Meter label={t("usage.photos")} used={usage.photos_used} limit={usage.photos_limit} />
      <p className="muted small">{t("usage.resets", { date: formatDay(usage.resets_on) })}</p>
    </section>
  );
}

/** Face grouping as recorded (R3). TODO(owner decision F12 / choice C2): what withdrawing does to albums already
 * made is not decided; the note says what the service does today and must change with the decision. */
function FacesCard({ me, notice }: { me: Me; notice: string | null }) {
  const on = me.face_consent && me.face_consent_at;
  return (
    <section className="panel" aria-labelledby="faces-title" data-testid="account-faces">
      <h2 id="faces-title" className="display">{t("account.faces")}</h2>
      <p>{on ? t("account.facesOn", { date: formatDay(me.face_consent_at!) }) : t("account.facesOff")}</p>
      {me.terms_accepted_at ? <p className="muted small">{t("account.terms", { date: formatDay(me.terms_accepted_at) })}</p> : null}
      {notice ? <p className="note" role="status">{notice}</p> : null}
      {on ? (
        <form action={withdrawFaces}>
          <p className="muted small">{t("account.withdrawNote")}</p>
          <button type="submit" className="tap outline">{t("account.withdraw")}</button>
        </form>
      ) : <Link className="tap outline" href="/welcome?next=%2Faccount">{t("account.agreeAgain")}</Link>}
    </section>
  );
}

type Search = Promise<{ withdrawn?: string; failed?: string }>;

function notice(search: Awaited<Search>): string | null {
  if (search.failed) return t("welcome.failed");
  return search.withdrawn ? t("account.withdrawn") : null;
}

export default async function AccountPage({ searchParams }: { searchParams: Search }) {
  const [me, jar, search] = await Promise.all([serverFeed().me(), cookies(), searchParams]);
  return (
    <>
      <TesterRibbon />
      <main className="page narrow">
        <Link className="tap back-link" href="/albums"><Icon name="back" />{t("album.back")}</Link>
        <h1 className="display">{t("account.title")}</h1>
        <p className="muted">{t("account.email", { email: me.email })}</p>
        {me.usage ? <UsageCard usage={me.usage} /> : null}
        <section className="panel">
          <DevSwitch initial={devViewOn(jar.get(DEV_COOKIE)?.value)} />
        </section>
        <FacesCard me={me} notice={notice(search)} />
        <section className="panel">
          <button type="button" className="tap outline" disabled={!clerkEnabled()} data-testid="sign-out">{t("account.signOut")}</button>
          {clerkEnabled() ? null : <p className="muted small">{t("account.signOutSoon")}</p>}
        </section>
      </main>
    </>
  );
}
