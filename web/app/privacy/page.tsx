/** Privacy (spec-122 R2): what is kept and for how long, where faces are processed, people and children in photos,
 * the consent date, what a shared link shows. The draft text (specs/122-public-website/legal/privacy.md) with a
 * "Draft, not approved" banner until the owner approves it. Open to everyone, signed in or not. */
import { LegalPage } from "@/components/LegalPage";
import { legalDoc } from "@/lib/docs";

export const metadata = { title: legalDoc("privacy").title };

export default function PrivacyPage() {
  return <LegalPage doc={legalDoc("privacy")} />;
}
