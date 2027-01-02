/** The owner's share page (spec-123 R10): one link for the album, the photos it shows (tap to hide one), its size,
 * expiry and people switch, and Turn off. Opened from Share in the album header for the size on screen. */
import type { Metadata } from "next";
import Link from "next/link";

import { Icon } from "@/components/Icon";
import { SharePanel, type ShareWords } from "@/components/SharePanel";
import { TesterRibbon } from "@/components/TesterRibbon";
import { t } from "@/lib/copy";
import { orNotFound } from "@/lib/load";
import { serverFeed } from "@/lib/server_feed";
import { DEFAULT_BEST, parseBest, SHARE_EXPIRY_DAYS, type Best } from "@/lib/types";

export const dynamic = "force-dynamic";

interface Props {
  params: Promise<{ id: string }>;
  searchParams: Promise<{ best?: string | string[] }>;
}

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const album = await orNotFound(serverFeed().album((await params).id));
  return { title: t("share.title", { name: album.name ?? t("albums.untitled") }) };
}

function words(): ShareWords {
  const keep = { n: "{n}", date: "{date}" };
  const keys = ["lede", "ledeOn", "create", "copy", "copied", "copyFailed", "send", "linkLabel", "on", "shows", "never",
    "endsOn", "settings", "size", "expiry", "expiryNever", "people", "peopleHint", "hideTitle", "hideHint", "hide",
    "hidden", "stop", "stopTitle", "stopBody", "stopConfirm", "stopCancel", "stopped", "saving"] as const;
  const out = Object.fromEntries(keys.map((k) => [k, t(`share.${k}`, keep)])) as Record<(typeof keys)[number], string>;
  return {
    ...out,
    hiddenOne: t("share.hiddenCount", { n: 1 }), hiddenMany: t("share.hiddenCount", keep),
    days: Object.fromEntries(SHARE_EXPIRY_DAYS.map((d) => [d, t("share.expiryDays", { n: d })])),
  };
}

export default async function SharePage({ params, searchParams }: Props) {
  const { id } = await params;
  const feed = serverFeed();
  const album = await orNotFound(feed.album(id));
  const name = album.name ?? t("albums.untitled");
  const ready = album.state === "done";
  const link = ready ? await orNotFound(feed.share(id)) : null;
  const asked = parseBest((await searchParams).best);
  const best = (link?.active ? link.best : asked === "all" ? DEFAULT_BEST : asked) as Exclude<Best, "all">;
  const photos = ready ? (await orNotFound(feed.photos(id, best))).photos.filter((p) => p.picked) : [];
  return (
    <>
      <TesterRibbon />
      <main className="page share-page" id="main" data-testid="share-page">
        <Link className="tap back-link" href={`/albums/${id}?best=${best}`}><Icon name="back" />{t("share.back")}</Link>
        <h1 className="display">{t("share.title", { name })}</h1>
        {link ? (
          <SharePanel albumId={id} link={link} best={best} photos={photos} words={words()} />
        ) : (
          <p className="note">{t("share.notReady")}</p>
        )}
      </main>
    </>
  );
}
