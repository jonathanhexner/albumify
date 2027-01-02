import { AlbumFrame } from "@/components/AlbumFrame";
import { MomentGrid } from "@/components/MomentGrid";
import { t } from "@/lib/copy";
import { orNotFound } from "@/lib/load";
import { groupMoments } from "@/lib/moments";
import { serverFeed } from "@/lib/server_feed";
import { gridWords } from "@/lib/view_words";

export const dynamic = "force-dynamic";
export const metadata = { title: t("leftOut.title") };

interface Props {
  params: Promise<{ id: string }>;
}

/** Every photo the album did not pick, with its reason (spec-122 R9; W4 adds "kept photo first"). */
export default async function LeftOutPage({ params }: Props) {
  const { id } = await params;
  const feed = serverFeed();
  const [album, page] = await Promise.all([orNotFound(feed.album(id)), orNotFound(feed.photos(id, "all"))]);
  const left = page.photos.filter((p) => !p.picked);
  return (
    <AlbumFrame album={album} section="leftOut">
      <p className="summary">{left.length ? t("leftOut.intro", { n: left.length }) : t("leftOut.empty")}</p>
      <MomentGrid albumId={id} days={groupMoments(left)} words={gridWords()} />
    </AlbumFrame>
  );
}
