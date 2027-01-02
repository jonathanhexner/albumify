/** Beta terms (spec-122 R3): the draft text (specs/122-public-website/legal/terms_beta.md), banner until approved. */
import { LegalPage } from "@/components/LegalPage";
import { legalDoc } from "@/lib/docs";

export const metadata = { title: legalDoc("terms").title };

export default function TermsPage() {
  return <LegalPage doc={legalDoc("terms")} />;
}
