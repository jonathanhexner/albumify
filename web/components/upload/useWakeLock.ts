"use client";
/** Keeps the screen awake while `on` (spec-122 R4: photos keep going while sending). The browser drops the lock
 * when the page is hidden, so it is asked for again each time the page is shown. */
import { useEffect } from "react";

export function useWakeLock(on: boolean): void {
  useEffect(() => {
    const wake = (navigator as Navigator & { wakeLock?: WakeLock }).wakeLock;
    if (!on || !wake) return;
    let lock: WakeLockSentinel | null = null;
    let stopped = false;
    const ask = () => {
      if (document.visibilityState !== "visible") return;
      wake.request("screen").then(
        (l) => (stopped ? void l.release() : (lock = l)),
        () => console.info("screen wake lock refused"),
      );
    };
    ask();
    document.addEventListener("visibilitychange", ask);
    return () => {
      stopped = true;
      document.removeEventListener("visibilitychange", ask);
      void lock?.release();
    };
  }, [on]);
}
