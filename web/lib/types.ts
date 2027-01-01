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
  created_at: string;
  usage: Usage | null;
  deleted_at: string | null;
  restore_until: string | null;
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
  deleted_at: string | null;
  restore_until: string | null;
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
