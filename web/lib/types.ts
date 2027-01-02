/** What the album service answers (sim_bench/public_api/schemas.py, spec-120). Field names match the JSON. */
export const BEST_SIZES = [5, 10, 20, 30, 50, "all"] as const;
export type Best = (typeof BEST_SIZES)[number];
export const DEFAULT_BEST: Best = 30;

export interface Usage {
  albums_used: number;
  albums_limit: number;
  photos_used: number;
  photos_limit: number;
  resets_on: string;
}

export interface Me {
  id: string;
  email: string;
  face_consent: boolean;
  face_consent_at: string | null;
  /** W0 (spec-122 R3): the beta terms, agreed with face grouping on the consent screen; kept if it is withdrawn */
  terms_accepted_at?: string | null;
  created_at: string;
  usage: Usage | null;
  deleted_at: string | null;
  restore_until: string | null;
  /** W0 (T0.1): the upload limits on GET /v1/me; until then the recorded feed serves contract/limits.json. */
  limits?: UploadLimits | null;
}

/** What an upload is checked against before anything is sent (web/contract/limits.json, configs/public.yaml). */
export interface UploadLimits {
  max_photos: number;
  max_file_mb: number;
  max_total_gb: number;
  types: string[];
  /** lower-case extension with the dot -> the one content type the service signs the upload link for */
  content_types: Record<string, string>;
  restore_days: number;
  upload_url_minutes: number;
}

export interface Step {
  step: string;
  status: string;
}

/** The album-service states, in order; `failed` can follow any of them. */
export const STATES = ["queued", "staging", "running", "loading", "done"] as const;

export interface Progress {
  state: string;
  steps: Step[];
  done: number;
  total: number;
  fraction: number;
}

export interface Album {
  job_id: string;
  name: string | null;
  status: string;
  state: string;
  created_at: string;
  n_photos: number;
  n_picks: number;
  error: string | null;
  style: string | null;
  progress?: Progress | null;
  rerun_of?: string | null;
  rerun_until?: string | null;
  rerun_styles?: string[];
  deleted_at: string | null;
  restore_until: string | null;
}

/** One file as the upload asks for it (FileSpec). */
export interface FileSpec {
  name: string;
  size: number;
  content_type: string | null;
}

export interface SignedFile {
  name: string;
  url: string;
  /** send exactly this Content-Type with the PUT, or storage refuses it */
  content_type: string;
}

export interface Estimate {
  runner: string;
  upload_minutes: number;
  processing_minutes: number;
}

export interface UploadTicket {
  upload_id: string;
  n_photos: number;
  total_bytes: number;
  estimate: Estimate;
  expires_at: string;
  files: SignedFile[];
}

export interface UploadComplete {
  job_id: string;
  status: string;
}

/** W0 (T0.2): new links for the files still to send, by their index in the upload. */
export interface Resigned {
  expires_at: string;
  files: (SignedFile & { index: number })[];
}

/** W0 (T0.3): a short-lived link that downloads a photo's high-quality copy (no location) as a file. */
export interface SaveLink {
  url: string;
  filename: string;
  expires_at: string;
}

export interface Photo {
  photo_id: string;
  rank: number | null;
  picked: boolean;
  reason: string;
  scene: number | null;
  taken_at: string | null;
  display_url: string | null;
  view_url: string | null;
}

export interface PhotosPage {
  best: number | "all";
  n_photos: number;
  n_picks: number;
  n_scenes: number;
  n_scenes_total: number;
  short: boolean;
  links_expire_at: string;
  photos: Photo[];
}

export interface Person {
  person_id: string;
  name: string | null;
  face_count: number;
  image_count: number;
  small: boolean;
  crop_url: string | null;
}

/** "5" | "all" | junk from a URL -> a Best size (the default for anything else). */
export function parseBest(raw: string | string[] | undefined): Best {
  const value = Array.isArray(raw) ? raw[0] : raw;
  const found = BEST_SIZES.find((b) => String(b) === value);
  return found ?? DEFAULT_BEST;
}

// --- spec-123: share links ---

/** The album's one share link as its owner sees it (GET / PUT /v1/albums/{id}/share); `active` false = none. */
export interface ShareLink {
  active: boolean;
  token: string | null;
  best: number;
  people: boolean;
  hidden: string[];
  created_at: string | null;
  expires_at: string | null;
}

/** What the owner sets (PUT body); `expires_in_days` null = until turned off, left out = keep the link's end. */
export interface ShareSettings {
  best: number;
  expires_in_days?: number | null;
  people: boolean;
  hidden: string[];
}

/** The expiry choices a link offers (configs/public.yaml share_expiry_days). */
export const SHARE_EXPIRY_DAYS = [7, 30, 90] as const;

/** One photo of a share link: numbered, never named (POST /v1/shared/album). */
export interface SharedPhoto {
  n: number;
  reason: string;
  scene: number | null;
  taken_at: string | null;
  display_url: string | null;
  view_url: string | null;
}

export interface SharedPerson {
  name: string;
  n_photos: number;
  crop_url: string | null;
}

/** What a share link shows: the album's name and its Best N minus hidden photos; people only if turned on. */
export interface SharedAlbum {
  name: string;
  best: number;
  n_shown: number;
  expires_at: string | null;
  links_expire_at: string;
  photos: SharedPhoto[];
  people: SharedPerson[];
}
