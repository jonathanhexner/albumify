/** Links for recorded images (spec-122 T1.7). The recorded bodies name images by a path relative to the trip
 * folder; a signer turns `<trip>/img/...` into a link the browser can load:
 *  - `LocalSigner`: this site's own `/tester-img/` route (development and the e2e tests, files on this PC);
 *  - `R2Signer`: a short-lived signed link to the private R2 prefix the tester images were uploaded to. */
import { AwsClient } from "aws4fetch";

export interface LinkSigner {
  sign(key: string, download?: string): Promise<string>;
}

export class LocalSigner implements LinkSigner {
  async sign(key: string, download?: string): Promise<string> {
    const path = `/tester-img/${key.split("/").map(encodeURIComponent).join("/")}`;
    return download ? `${path}?download=${encodeURIComponent(download)}` : path;
  }
}

export interface R2Settings {
  accountId: string;
  accessKeyId: string;
  secretAccessKey: string;
  bucket: string;
  prefix: string;
  expiresSeconds: number;
}

export class R2Signer implements LinkSigner {
  private readonly client: AwsClient;

  constructor(private readonly settings: R2Settings) {
    this.client = new AwsClient({
      accessKeyId: settings.accessKeyId,
      secretAccessKey: settings.secretAccessKey,
      service: "s3",
      region: "auto",
    });
  }

  async sign(key: string, download?: string): Promise<string> {
    const { accountId, bucket, prefix, expiresSeconds } = this.settings;
    const url = new URL(`https://${accountId}.r2.cloudflarestorage.com/${bucket}/${prefix}${key}`);
    url.searchParams.set("X-Amz-Expires", String(expiresSeconds));
    if (download) url.searchParams.set("response-content-disposition", `attachment; filename="${download}"`);
    const signed = await this.client.sign(url.toString(), { method: "GET", aws: { signQuery: true } });
    return signed.url;
  }
}

/** The R2 object key prefix the tester images live under (uploaded by scripts/predeploy.mjs). */
export const TESTER_PREFIX = "tester/recorded/";

export function signerFromEnv(env: Record<string, string | undefined>): LinkSigner {
  if (env.ALBUMIFY_IMAGES !== "r2") return new LocalSigner();
  const need = ["R2_ACCOUNT_ID", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_BUCKET"] as const;
  const missing = need.filter((name) => !env[name]);
  if (missing.length) throw new Error(`ALBUMIFY_IMAGES=r2 needs ${missing.join(", ")}`);
  return new R2Signer({
    accountId: env.R2_ACCOUNT_ID!,
    accessKeyId: env.R2_ACCESS_KEY_ID!,
    secretAccessKey: env.R2_SECRET_ACCESS_KEY!,
    bucket: env.R2_BUCKET!,
    prefix: TESTER_PREFIX,
    expiresSeconds: 3600,
  });
}
