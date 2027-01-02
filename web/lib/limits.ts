/** The album service's upload and restore limits as generated from configs/public.yaml (web/contract/limits.json,
 * `python -m scripts.export_web_contract`). Used where the site must say a number before asking the service, e.g. how
 * long a deleted album is kept, shown in the confirm before the delete. */
import limitsJson from "@/contract/limits.json";
import type { UploadLimits } from "@/lib/types";

export const SERVICE_LIMITS = limitsJson as UploadLimits;
