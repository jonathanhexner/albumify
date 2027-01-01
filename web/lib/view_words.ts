/** The words the client-side grid and photo view need, read from web/wording/en.json on the server. */
import type { GridWords } from "@/components/MomentGrid";
import { t } from "@/lib/copy";

function raw(key: string): string {
  // keep {i} {n} {reason} placeholders for the client to fill
  return t(key, { i: "{i}", n: "{n}", reason: "{reason}" });
}

export function gridWords(): GridWords {
  return {
    moment: raw("album.moment"),
    alone: t("album.alone"),
    noDate: t("album.noDate"),
    noDateWhy: t("album.noDateWhy"),
    openPhoto: raw("album.openPhoto"),
    view: {
      close: t("photo.close"),
      previous: t("photo.previous"),
      next: t("photo.next"),
      counter: raw("photo.counter"),
      save: t("photo.save"),
      info: t("photo.info"),
      why: t("photo.why"),
      whyOut: t("photo.whyOut"),
      noDate: t("photo.noDate"),
      moment: raw("photo.moment"),
      hint: t("photo.hint"),
    },
  };
}
