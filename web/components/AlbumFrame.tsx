/** Album mode (spec-122 R7): inside an album the frame belongs to it. A compact sticky header (back, name, Best
 * switch, save) and the album's sections, as a bottom bar on a phone and a side rail on a desktop; both stay on
 * screen while the photos scroll (mock v7 gap G5). */
import Link from "next/link";
import type { ReactNode } from "react";

import { Icon, type IconName } from "@/components/Icon";
import { TesterRibbon } from "@/components/TesterRibbon";
import { t } from "@/lib/copy";
import { BEST_SIZES, type Album, type Best } from "@/lib/types";

export type Section = "photos" | "people" | "leftOut";

interface FrameProps {
  album: Album;
  section: Section;
  best?: Best;
  actions?: ReactNode;
  /** false while the album is being made: there are no sections to open yet */
  sections?: boolean;
  children: ReactNode;
}

const SECTIONS: { id: Section; icon: IconName; path: string }[] = [
  { id: "photos", icon: "photos", path: "" },
  { id: "people", icon: "people", path: "/people" },
  { id: "leftOut", icon: "leftOut", path: "/left-out" },
];

export function AlbumFrame({ album, section, best, actions, sections = true, children }: FrameProps) {
  const name = album.name ?? t("albums.untitled");
  return (
    <>
      <TesterRibbon />
      <div className={sections ? "frame" : "frame bare"}>
        {sections ? <Sections albumId={album.job_id} section={section} /> : null}
        <div className="content">
          <header className="album-header">
            <div className="row">
              <Link className="tap icon" href="/albums" aria-label={t("album.back")}>
                <Icon name="back" />
                <span className="back-label">{t("album.back")}</span>
              </Link>
              <h1 className="display">{name}</h1>
              {actions}
            </div>
            {best !== undefined ? <BestSwitch albumId={album.job_id} best={best} /> : null}
          </header>
          <main id="photos" className="album-main">
            {children}
          </main>
        </div>
      </div>
    </>
  );
}

function Sections({ albumId, section }: { albumId: string; section: Section }) {
  return (
    <nav className="sections" aria-label={t("album.sections")}>
      {SECTIONS.map((s) => (
        <Link key={s.id} href={`/albums/${albumId}${s.path}`} aria-current={s.id === section ? "page" : undefined}>
          <Icon name={s.icon} />
          {t(`album.${s.id}`)}
        </Link>
      ))}
    </nav>
  );
}

function BestSwitch({ albumId, best }: { albumId: string; best: Best }) {
  return (
    <nav className="best" aria-label={t("album.bestLabel")}>
      <span className="label">{t("album.best")}</span>
      {BEST_SIZES.map((size) => (
        <Link
          key={size}
          href={`/albums/${albumId}?best=${size}`}
          aria-current={size === best ? "page" : undefined}
          aria-label={size === "all" ? t("album.allLong") : `${t("album.best")} ${size}`}
          scroll={false}
        >
          {size === "all" ? t("album.all") : size}
        </Link>
      ))}
    </nav>
  );
}
