/** An album-service failure the site can put into words (spec-122 R14): HTTP status + machine code. */
export class ApiError extends Error {
  readonly status: number;
  readonly code: string;

  constructor(status: number, code: string, message?: string) {
    super(message ?? `${status} ${code}`);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
  }
}

const CODE_BY_STATUS: Record<number, string> = {
  400: "bad_request",
  401: "sign_in_again",
  403: "forbidden",
  404: "not_found",
  409: "not_ready",
  413: "too_large",
  422: "bad_request",
  429: "monthly_limit",
};

/** The machine code for a status when the body carries none (the service adds codes in W0). */
export function codeForStatus(status: number): string {
  return CODE_BY_STATUS[status] ?? (status >= 500 ? "service_down" : "unknown");
}
