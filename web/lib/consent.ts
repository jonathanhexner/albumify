/** First-visit consent (spec-122 R3). The album service refuses an upload until the account has agreed to face
 * grouping and the beta terms (`AccountRepo.require_consent`); the site asks for both on /welcome before Albums or
 * Upload open, and records them with POST /v1/me/consent. Account can withdraw face grouping (DELETE). */
import type { Me } from "@/lib/types";

export function needsConsent(me: Pick<Me, "face_consent" | "terms_accepted_at">): boolean {
  return !me.face_consent || !me.terms_accepted_at;
}

/** Where /welcome goes after agreeing: a path on this site only (never another address from the query). */
export function nextPath(raw: unknown): string {
  const value = typeof raw === "string" ? raw : "";
  return /^\/(?!\/)[A-Za-z0-9/_?=&.-]*$/.test(value) ? value : "/albums";
}

/** Both boxes ticked on the consent form (the service needs both, so the site asks for both). */
export function agreedToBoth(form: FormData): boolean {
  return form.get("faces") === "on" && form.get("terms") === "on";
}
