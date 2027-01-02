"use client";
/** React side of `UploadRun` (lib/upload_run.ts): one run per screen, read as an external store, the right
 * transport (simulated in the tester build), photos handed over from the Albums page, and carrying on by itself
 * when the connection or the screen comes back (R4: "after the phone sleeps it carries on by itself"). Runs in the
 * browser only (the upload screen is not rendered on the server: it reads the saved upload from localStorage). */
import { useRouter } from "next/navigation";
import { useEffect, useState, useSyncExternalStore } from "react";

import { finishUpload, resignUpload, startUpload } from "@/app/upload/actions";
import { takeHandOff } from "@/components/upload/handoff";
import { HttpTransport, SimulatedTransport } from "@/lib/transport";
import { MADE_KEY, UploadRun, type MadeSummary } from "@/lib/upload_run";
import type { UploadLimits, Usage } from "@/lib/types";

function makeStore(limits: UploadLimits, usage: Usage | null, simulate: number | null, open: (jobId: string) => void) {
  const subscribers = new Set<() => void>();
  const made = (jobId: string, summary: MadeSummary) => {
    localStorage.setItem(`${MADE_KEY}${jobId}`, JSON.stringify(summary));
    open(jobId);
  };
  const run = new UploadRun({
    start: startUpload, resign: resignUpload, finish: finishUpload, store: localStorage,
    transport: simulate !== null ? new SimulatedTransport(simulate) : new HttpTransport(), made,
    onChange: () => subscribers.forEach((fn) => fn()),
  }, limits, usage);
  const subscribe = (fn: () => void) => {
    subscribers.add(fn);
    return () => { subscribers.delete(fn); };
  };
  return { run, subscribe };
}

export function useUploadRun(limits: UploadLimits, usage: Usage | null, simulate: number | null) {
  const router = useRouter();
  const [store] = useState(() => makeStore(limits, usage, simulate, (id) => router.push(`/albums/${encodeURIComponent(id)}`)));
  const view = useSyncExternalStore(store.subscribe, () => store.run.state, () => store.run.state);

  useEffect(() => {
    const handed = takeHandOff();            // photos picked or dropped on the Albums page (taken once)
    if (handed) void store.run.choose(handed);
  }, [store]);

  const paused = view.phase === "paused";
  useEffect(() => {
    if (!paused) return;
    const again = () => {
      if (document.visibilityState === "visible" && navigator.onLine) void store.run.retry();
    };
    window.addEventListener("online", again);
    document.addEventListener("visibilitychange", again);
    return () => {
      window.removeEventListener("online", again);
      document.removeEventListener("visibilitychange", again);
    };
  }, [paused, store]);

  return { view, run: store.run };
}
