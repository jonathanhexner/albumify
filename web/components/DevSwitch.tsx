"use client";
/** The developer view switch (spec-122 R12, decision 13: anyone can switch it on). Kept in a cookie so the album
 * pages can read it on the server when the developer tab lands. */
import { useState } from "react";

import { t } from "@/lib/copy";
import { DEV_COOKIE } from "@/lib/dev_view";

const YEAR_S = 365 * 24 * 60 * 60;

export function DevSwitch({ initial }: { initial: boolean }) {
  const [on, setOn] = useState(initial);
  const flip = () => {
    const next = !on;
    document.cookie = `${DEV_COOKIE}=${next ? "1" : "0"}; path=/; max-age=${YEAR_S}; samesite=lax`;
    console.info("developer view", { on: next });
    setOn(next);
  };
  return (
    <button type="button" role="switch" aria-checked={on} className="switch" onClick={flip} data-testid="dev-switch">
      <span className="switch-text">
        <span className="switch-label">{t("account.developer")}</span>
        <span className="muted small">{t("account.developerHint")}</span>
      </span>
      <span className="switch-track" aria-hidden="true"><span className="switch-knob" /></span>
      <span className="visually-hidden">{on ? t("account.developerOn") : t("account.developerOff")}</span>
    </button>
  );
}
