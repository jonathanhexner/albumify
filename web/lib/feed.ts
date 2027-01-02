/** The interfaces the pages read and change albums through (spec-122 R1, decision 30). Two sources implement all
 * three: the live album-service client (`ApiClient`) and the recorded albums (`RecordedFeed`); `ALBUMIFY_FEED`
 * picks one. Split by job so a page needs only what it uses: reading albums, the delete / restore story (R11),
 * making a new album from an upload (R4), and the album's share link (spec-123). */
import type {
  Album, Best, FileSpec, Me, Person, PhotosPage, Resigned, ShareLink, ShareSettings, UploadComplete, UploadLimits, UploadTicket,
} from "@/lib/types";

export interface AlbumFeed {
  me(): Promise<Me>;
  albums(): Promise<Album[]>;
  album(id: string): Promise<Album>;
  photos(id: string, best: Best): Promise<PhotosPage>;
  people(id: string): Promise<Person[]>;
  renamePerson(id: string, personId: string, name: string): Promise<Person[]>;
  /** A link that downloads the photo's view copy (no location in it) as a file. */
  saveLink(id: string, photoId: string): Promise<string>;
}

/** R6, R11: deleted albums stay restorable for `restore_days`; they still count toward the month. */
export interface AlbumShelf {
  deletedAlbums(): Promise<Album[]>;
  deleteAlbum(id: string): Promise<void>;
  restoreAlbum(id: string): Promise<Album>;
  deleteForGood(id: string): Promise<void>;
}

/** R4: an upload is checked against the limits, gets one signed link per file, and becomes an album at complete. */
export interface UploadDesk {
  limits(): Promise<UploadLimits>;
  createUpload(files: FileSpec[], name: string | null): Promise<UploadTicket>;
  resign(uploadId: string, missing: number[]): Promise<Resigned>;
  /** `name`: the trip name if it changed after the upload started (W0: complete takes an optional name). */
  completeUpload(uploadId: string, name?: string | null): Promise<UploadComplete>;
}

/** R3: face grouping and the beta terms, agreed once on the consent screen; face grouping can be withdrawn. */
export interface ConsentDesk {
  /** POST /v1/me/consent: records face grouping and the beta terms (each once; the dates never move). */
  agree(): Promise<Me>;
  /** DELETE /v1/me/consent: face grouping withdrawn; the terms stay agreed. */
  withdrawFaces(): Promise<Me>;
}

/** spec-123: the album's one share link, made, changed and turned off by its owner. */
export interface ShareDesk {
  /** GET /v1/albums/{id}/share: the link, or `active` false when there is none. */
  share(id: string): Promise<ShareLink>;
  /** PUT: makes the link (a new token) or changes its size, expiry, people and hidden photos (the token stays). */
  setShare(id: string, settings: ShareSettings): Promise<ShareLink>;
  /** DELETE: the link stops working at once; sharing again makes a new one. */
  stopSharing(id: string): Promise<void>;
}

export type Feed = AlbumFeed & AlbumShelf & UploadDesk & ConsentDesk & ShareDesk;

export type FeedKind = "live" | "recorded";

export function feedKind(env: Record<string, string | undefined>): FeedKind {
  return env.ALBUMIFY_FEED === "recorded" ? "recorded" : "live";
}
