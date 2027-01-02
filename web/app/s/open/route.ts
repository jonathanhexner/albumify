/** POST /s/open {token}: the album a share link shows (spec-123 R11), from the sealed share source. */
import { answer, shareRead, tokenOf, viewerOf } from "@/app/s/share_answer";
import { sharedFromEnv } from "@/lib/shared";

export const dynamic = "force-dynamic";

export async function POST(request: Request) {
  const asked = await tokenOf(request);
  if (!asked) return answer({ code: "link_off" }, 404);
  return shareRead("open", () => sharedFromEnv(process.env, viewerOf(request)).album(asked.token));
}
