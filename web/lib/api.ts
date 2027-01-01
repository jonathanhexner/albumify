/** The live album-service client (spec-122 R1, T1.3): one method per route, a fresh sign-in token on every
 * request, one retry with a new token after a 401, errors as `ApiError` (status + machine code). */
import type { AlbumFeed } from "@/lib/feed";
import { ApiError, codeForStatus } from "@/lib/errors";
import type { Album, Best, Me, Person, PhotosPage } from "@/lib/types";

export type TokenSource = (fresh: boolean) => Promise<string | null>;
export type Fetch = typeof fetch;

interface RequestSpec {
  method?: string;
  path: string;
  body?: unknown;
}

export class ApiClient implements AlbumFeed {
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

  private async call<T>(spec: RequestSpec): Promise<T> {
    let response = await this.send(spec, false);
    if (response.status === 401) {
      response = await this.send(spec, true);
    }
    if (!response.ok) {
      throw await toError(response);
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

async function toError(response: Response): Promise<ApiError> {
  const body = (await response.json().catch(() => ({}))) as { code?: unknown };
  const code = typeof body.code === "string" ? body.code : codeForStatus(response.status);
  return new ApiError(response.status, code);
}
