/** The live album-service client (spec-122 R1, T1.3): one method per route, a fresh sign-in token on every
 * request, one retry with a new token after a 401, errors as `ApiError` (status + machine code). Routes and bodies
 * are checked against the service's OpenAPI copy in web/contract/ by tests/unit/contract.test.ts; the two routes
 * W0 still has to add (re-sign an upload, delete for good) are listed there as pending. */
import type { Feed } from "@/lib/feed";
import { ApiError, toApiError } from "@/lib/errors";
import type {
  Album, Best, FileSpec, Me, Person, PhotosPage, Resigned, UploadComplete, UploadLimits, UploadTicket,
} from "@/lib/types";

export type TokenSource = (fresh: boolean) => Promise<string | null>;
export type Fetch = typeof fetch;

interface RequestSpec {
  method?: string;
  path: string;
  body?: unknown;
}

export class ApiClient implements Feed {
  constructor(
    private readonly baseUrl: string,
    private readonly token: TokenSource,
    private readonly fetcher: Fetch = fetch,
  ) {}

  me(): Promise<Me> {
    return this.call({ path: "/v1/me" });
  }

  albums(): Promise<Album[]> {
    return this.call({ path: "/v1/albums" });
  }

  album(id: string): Promise<Album> {
    return this.call({ path: `/v1/albums/${enc(id)}` });
  }

  photos(id: string, best: Best): Promise<PhotosPage> {
    return this.call({ path: `/v1/albums/${enc(id)}/photos?best=${enc(String(best))}` });
  }

  people(id: string): Promise<Person[]> {
    return this.call({ path: `/v1/albums/${enc(id)}/people` });
  }

  renamePerson(id: string, personId: string, name: string): Promise<Person[]> {
    return this.call({ method: "PATCH", path: `/v1/albums/${enc(id)}/people/${enc(personId)}`, body: { name } });
  }

  /** W0 (T0.3) adds the download link route; until then the service answers 404 and the site says so. */
  async saveLink(id: string, photoId: string): Promise<string> {
    const out = await this.call<{ url: string }>({ path: `/v1/albums/${enc(id)}/photos/${enc(photoId)}/save` });
    return out.url;
  }

  // --- R6, R11: deleted albums ---

  deletedAlbums(): Promise<Album[]> {
    return this.call({ path: "/v1/albums?deleted=true" });
  }

  deleteAlbum(id: string): Promise<void> {
    return this.call({ method: "DELETE", path: `/v1/albums/${enc(id)}` });
  }

  restoreAlbum(id: string): Promise<Album> {
    return this.call({ method: "POST", path: `/v1/albums/${enc(id)}/restore` });
  }

  /** Pending W0: the service sweeps deleted albums after restore_days; a "now" route is still to be added. */
  deleteForGood(id: string): Promise<void> {
    return this.call({ method: "POST", path: `/v1/albums/${enc(id)}/purge` });
  }

  // --- R4: uploads ---

  /** The limits come with the account (W0 T0.1); a service without them cannot be checked first, so say so. */
  async limits(): Promise<UploadLimits> {
    const me = await this.me();
    if (!me.limits) throw new ApiError(501, "limits_unavailable");
    return me.limits;
  }

  createUpload(files: FileSpec[], name: string | null): Promise<UploadTicket> {
    return this.call({ method: "POST", path: "/v1/uploads", body: { files, name } });
  }

  /** Pending W0 (T0.2): new links for the files not sent yet, by index. */
  resign(uploadId: string, missing: number[]): Promise<Resigned> {
    return this.call({ method: "POST", path: `/v1/uploads/${enc(uploadId)}/resign`, body: { missing } });
  }

  /** The name goes along only when it changed (pending W0: today the route reads no body). */
  completeUpload(uploadId: string, name: string | null = null): Promise<UploadComplete> {
    const body = name ? { name } : undefined;
    return this.call({ method: "POST", path: `/v1/uploads/${enc(uploadId)}/complete`, body });
  }

  private async call<T>(spec: RequestSpec): Promise<T> {
    let response = await this.send(spec, false);
    if (response.status === 401) {
      response = await this.send(spec, true);
    }
    if (!response.ok) {
      throw toApiError(response.status, await response.json().catch(() => ({})));
    }
    return (response.status === 204 ? undefined : await response.json()) as T;
  }

  private async send(spec: RequestSpec, fresh: boolean): Promise<Response> {
    const token = await this.token(fresh);
    const headers: Record<string, string> = { Accept: "application/json" };
    if (token) headers.Authorization = `Bearer ${token}`;
    if (spec.body !== undefined) headers["Content-Type"] = "application/json";
    return this.fetcher(`${this.baseUrl}${spec.path}`, {
      method: spec.method ?? "GET",
      headers,
      body: spec.body === undefined ? undefined : JSON.stringify(spec.body),
      cache: "no-store",
    });
  }
}

function enc(part: string): string {
  return encodeURIComponent(part);
}
