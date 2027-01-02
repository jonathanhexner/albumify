/** POST /s/save {token, n}: a short-lived link that downloads the share link's n-th photo (spec-123 R8). */
import { answer, shareRead, tokenOf, viewerOf } from "@/app/s/share_answer";
import { sharedFromEnv } from "@/lib/shared";

export const dynamic = "force-dynamic";

export async function POST(request: Request) {
  const asked = await tokenOf(request);
  if (!asked || !Number.isInteger(asked.n) || asked.n < 1) return answer({ code: "link_off" }, 404);
  return shareRead("save", async () => {
    const url = await sharedFromEnv(process.env, viewerOf(request)).saveLink(asked.token, asked.n);
    return url === null ? null : { url };
  });
}
