/** The album-service states in the site's order (spec-122 R5). Words live in wording/en.json `states.*`; this module
 * only knows the order, which states are final, and which step of the progress line a state is. */
import { STATES } from "@/lib/types";

export type StepMark = "done" | "now" | "later";

export function isFinal(state: string): boolean {
  return state === "done" || state === "failed";
}

export function isKnown(state: string): boolean {
  return state === "failed" || (STATES as readonly string[]).includes(state);
}

/** Each step of the line (queued ... done) as done, now or later; a failed album marks nothing as now. */
export function steps(state: string): { state: string; mark: StepMark }[] {
  const at = (STATES as readonly string[]).indexOf(state);
  return STATES.map((s, i) => ({ state: s, mark: markOf(i, at, state) }));
}

function markOf(i: number, at: number, state: string): StepMark {
  if (state === "done" || i < at) return "done";
  return i === at ? "now" : "later";
}
