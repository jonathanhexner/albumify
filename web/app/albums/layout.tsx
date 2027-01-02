/** Albums and everything inside an album open after the consent screen (spec-122 R3). */
import type { ReactNode } from "react";

import { requireConsent } from "@/lib/consent_gate";

export const dynamic = "force-dynamic";

export default async function AlbumsLayout({ children }: { children: ReactNode }) {
  await requireConsent("/albums");
  return <>{children}</>;
}
