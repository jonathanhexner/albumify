/** The one interface the pages read albums through (spec-122 R1, decision 30). Two sources implement it: the live
 * album-service client (`ApiClient`) and the recorded albums (`RecordedFeed`); `ALBUMIFY_FEED` picks one. */
import type { Album, Best, Me, Person, PhotosPage } from "@/lib/types";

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

export type FeedKind = "live" | "recorded";

export function feedKind(env: Record<string, string | undefined>): FeedKind {
  return env.ALBUMIFY_FEED === "recorded" ? "recorded" : "live";
}
