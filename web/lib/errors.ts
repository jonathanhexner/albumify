/** An album-service failure the site can put into words (spec-122 R14): HTTP status + machine code, and the reset
 * date when a monthly limit was hit. */
export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly resetsOn: string | null;

  constructor(status: number, code: string, resetsOn: string | null = null) {
    super(`${status} ${code}`);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.resetsOn = resetsOn;
  }
}

const CODE_BY_STATUS: Record<number, string> = {
  400: "bad_request",
  401: "sign_in_again",
  403: "forbidden",
  404: "not_found",
  409: "not_ready",
  410: "too_late",
  413: "too_large",
  415: "bad_type",
  422: "bad_request",
  429: "monthly_limit",
};

/** The machine code for a status when the body carries none (every album-service answer has one since W0; a
 * proxy or network error may not). */
export function codeForStatus(status: number): string {
  return CODE_BY_STATUS[status] ?? (status >= 500 ? "service_down" : "unknown");
}

interface ErrorBody {
  code?: unknown;
  detail?: unknown;
}

function field(detail: unknown, name: string): string | null {
  if (typeof detail !== "object" || detail === null) return null;
  const value = (detail as Record<string, unknown>)[name];
  return typeof value === "string" ? value : null;
}

/** An error body -> `ApiError`. The code is the body's `code` (W0: web/contract/errors.json), else a wording key
 * in `detail.status` (`busy`, `too_late` ...), else one picked by the status. Never the service's message. */
export function toApiError(status: number, body: unknown): ApiError {
  const b = (typeof body === "object" && body !== null ? body : {}) as ErrorBody;
  const resetsOn = field(b.detail, "resets_on");
  const byStatus = status === 503 && resetsOn ? "spend_cap" : codeForStatus(status);   // 503 + a date: the spend cap
  const code = (typeof b.code === "string" ? b.code : null) ?? field(b.detail, "status") ?? byStatus;
  return new ApiError(status, code, resetsOn);
}
