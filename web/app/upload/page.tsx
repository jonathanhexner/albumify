/** New album (spec-122 R4): the limits and this month's usage come from the album service first, then the upload
 * screen takes over in the browser. In the tester build the photos are not sent (see SimulatedTransport). */
import Link from "next/link";

import { Icon } from "@/components/Icon";
import { TesterRibbon } from "@/components/TesterRibbon";
import { UploadScreen } from "@/components/upload/UploadScreen";
import { forError, t } from "@/lib/copy";
import { feedKind } from "@/lib/feed";
import { usageLine } from "@/lib/numbers";
import { requireConsent } from "@/lib/consent_gate";
import { serverFeed } from "@/lib/server_feed";
import { SIMULATED_MBPS } from "@/lib/transport";

export const dynamic = "force-dynamic";
export const metadata = { title: t("upload.title") };

/** Tester build: how fast the pretend send goes (ALBUMIFY_SIM_MBPS, megabytes a second; e2e makes it slow enough to
 * reload part way). The live build sends for real: null. */
function simulatedSpeed(): number | null {
  if (feedKind(process.env) !== "recorded") return null;
  return (Number(process.env.ALBUMIFY_SIM_MBPS) || SIMULATED_MBPS) * 1024 * 1024;
}

export default async function UploadPage() {
  const feed = serverFeed();
  await requireConsent("/upload");   // R3: no upload before face grouping and the beta terms are agreed
  // no limits = nothing can be checked first, so the screen says so instead of offering an upload (R4)
  const [limits, me] = await Promise.all([
    feed.limits().then((value) => ({ value, error: null }), (error: unknown) => ({ value: null, error })),
    feed.me(),
  ]);
  return (
    <>
      <TesterRibbon />
      <main className="page narrow">
        <Link className="tap back-link" href="/albums"><Icon name="back" />{t("album.back")}</Link>
        <h1 className="display">{t("upload.title")}</h1>
        <p className="lede">{t("upload.intro")}</p>
        {limits.value === null ? <p className="warn" role="alert">{forError(limits.error)}</p> : (
          <UploadScreen limits={limits.value} usage={me.usage} usageText={me.usage ? usageLine(me.usage) : null}
            simulate={simulatedSpeed()} />
        )}
      </main>
    </>
  );
}
