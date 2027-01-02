/** Upload logic (spec-122 R4, T3.1), framework-free so it is tested without a browser.
 *
 *   checkFiles     the picked files against the service's limits and this month's usage, before anything is sent:
 *                  each refused file gets a reason; a blocker stops the whole upload (too many, over the month)
 *   UploadSession  what was sent, kept in the browser (localStorage) by file name, size and date, so after a reload
 *                  the same photos picked again are matched and only the missing ones are sent
 *   Uploader       sends several files at a time, retries each, and asks for new links when the old ones expired
 *                  (after the phone slept) or storage refused them as expired (403) */
import type { Resigned, SignedFile, UploadLimits, Usage } from "@/lib/types";

/** What the browser's File gives us (a File satisfies it). */
export interface PickedFile {
  name: string;
  size: number;
  type: string;
  lastModified: number;
}

export type Refusal = "type" | "mismatch" | "empty" | "too_big" | "duplicate";
export type Blocker = "nothing" | "too_many" | "total_too_big" | "month_albums" | "month_photos";

export interface Checked<F extends PickedFile> {
  accepted: { file: F; contentType: string }[];
  refused: { file: F; reason: Refusal }[];
  blocker: Blocker | null;
  bytes: number;
}

const MB = 1024 * 1024;

function extension(name: string): string {
  const dot = name.lastIndexOf(".");
  return dot < 0 ? "" : name.slice(dot).toLowerCase();
}

export function fileKey(f: Pick<PickedFile, "name" | "size" | "lastModified">): string {
  return `${f.name}|${f.size}|${f.lastModified}`;
}

/** Why one file can't go, or null. `seen` holds the files already accepted (a second copy is a duplicate). */
function refusal(file: PickedFile, contentType: string | undefined, limits: UploadLimits, seen: Set<string>): Refusal | null {
  if (!contentType) return "type";
  const said = file.type.toLowerCase();
  if (said && said !== contentType && said !== "application/octet-stream") return "mismatch";
  if (file.size <= 0) return "empty";
  if (file.size > limits.max_file_mb * MB) return "too_big";
  return seen.has(fileKey(file)) ? "duplicate" : null;
}

function blocker(n: number, bytes: number, limits: UploadLimits, usage: Usage | null): Blocker | null {
  if (n === 0) return "nothing";
  if (n > limits.max_photos) return "too_many";
  if (bytes > limits.max_total_gb * 1024 * MB) return "total_too_big";
  if (usage && usage.albums_used + 1 > usage.albums_limit) return "month_albums";
  if (usage && usage.photos_used + n > usage.photos_limit) return "month_photos";
  return null;
}

export function checkFiles<F extends PickedFile>(files: F[], limits: UploadLimits, usage: Usage | null): Checked<F> {
  const out: Checked<F> = { accepted: [], refused: [], blocker: null, bytes: 0 };
  const seen = new Set<string>();
  for (const file of files) {
    const contentType = limits.content_types[extension(file.name)];
    const reason = refusal(file, contentType, limits, seen);
    if (reason) {
      out.refused.push({ file, reason });
      continue;
    }
    seen.add(fileKey(file));
    out.accepted.push({ file, contentType });
    out.bytes += file.size;
  }
  out.blocker = blocker(out.accepted.length, out.bytes, limits, usage);
  return out;
}

// ---------------------------------------------------------------------------------------------------------------

export interface KeyValue {
  getItem(key: string): string | null;
  setItem(key: string, value: string): void;
  removeItem(key: string): void;
}

export interface SessionFile {
  name: string;
  size: number;
  lastModified: number;
}

export interface SessionData {
  uploadId: string;
  name: string | null;
  expiresAt: string;
  files: SessionFile[];
  sent: number[];
  chosen: number;
  refused: number;
}

export const SESSION_KEY = "albumify.upload";

/** One upload in progress, remembered in the browser so a reload can carry on (only one at a time). */
export class UploadSession {
  private readonly sentSet: Set<number>;

  constructor(
    readonly data: SessionData,
    private readonly store: KeyValue,
  ) {
    this.sentSet = new Set(data.sent);
  }

  static load(store: KeyValue): UploadSession | null {
    const raw = store.getItem(SESSION_KEY);
    if (!raw) return null;
    const data = JSON.parse(raw) as SessionData;
    return Array.isArray(data.files) && typeof data.uploadId === "string" ? new UploadSession(data, store) : null;
  }

  get uploadId(): string {
    return this.data.uploadId;
  }

  get sent(): ReadonlySet<number> {
    return this.sentSet;
  }

  missing(): number[] {
    return this.data.files.map((_, i) => i).filter((i) => !this.sentSet.has(i));
  }

  markSent(index: number): void {
    this.sentSet.add(index);
    this.save();
  }

  setExpiry(expiresAt: string): void {
    this.data.expiresAt = expiresAt;
    this.save();
  }

  /** The picked files that are still to send, by their index in this upload (matched by name, size and date). */
  match<F extends PickedFile>(picked: F[]): Map<number, F> {
    const byKey = new Map(picked.map((f) => [fileKey(f), f]));
    const found = new Map<number, F>();
    for (const i of this.missing()) {
      const file = byKey.get(fileKey(this.data.files[i]));
      if (file) found.set(i, file);
    }
    return found;
  }

  save(): void {
    this.store.setItem(SESSION_KEY, JSON.stringify({ ...this.data, sent: [...this.sentSet] }));
  }

  clear(): void {
    this.store.removeItem(SESSION_KEY);
  }
}

// ---------------------------------------------------------------------------------------------------------------

/** Puts one file at a signed link; throws `SendError` with the storage answer's status (0 = no network). */
export interface Transport {
  put(url: string, file: Blob, contentType: string, onBytes: (sent: number) => void): Promise<void>;
}

export class SendError extends Error {
  constructor(readonly status: number) {
    super(`upload failed: ${status}`);
    this.name = "SendError";
  }
}

export interface SendProgress {
  sent: number;
  total: number;
  bytesSent: number;
  bytesTotal: number;
}

export interface SendJob {
  session: UploadSession;
  files: Map<number, Blob>;
  links: Map<number, SignedFile>;
  resign: (missing: number[]) => Promise<Resigned>;
  onProgress: (p: SendProgress) => void;
}

export interface UploaderOptions {
  parallel: number;
  retries: number;
  sleep: (ms: number) => Promise<void>;
  now: () => number;
}

/** A link is renewed this long before it expires, so a file never starts on a link about to die. */
export const RENEW_MARGIN_MS = 5 * 60 * 1000;
const EXPIRED = 403;

const DEFAULTS: UploaderOptions = {
  parallel: 4,
  retries: 3,
  sleep: (ms) => new Promise((resolve) => setTimeout(resolve, ms)),
  now: () => Date.now(),
};

export class Uploader {
  readonly options: UploaderOptions;

  constructor(private readonly transport: Transport, options: Partial<UploaderOptions> = {}) {
    this.options = { ...DEFAULTS, ...options };
  }

  /** Sends every file of `job.files` not yet sent; returns the indexes that still failed after the retries. */
  async send(job: SendJob): Promise<number[]> {
    await this.renewIfDue(job);
    const queue = [...job.files.keys()].filter((i) => !job.session.sent.has(i));
    const counter = new Progress(job);
    const failed: number[] = [];
    const worker = async () => {
      for (let i = queue.shift(); i !== undefined; i = queue.shift()) {
        if (!(await this.sendOne(job, i, counter))) failed.push(i);
      }
    };
    await Promise.all(Array.from({ length: this.options.parallel }, worker));
    return failed.sort((a, b) => a - b);
  }

  private async sendOne(job: SendJob, index: number, counter: Progress): Promise<boolean> {
    for (let attempt = 0; attempt <= this.options.retries; attempt += 1) {
      const outcome = await this.attempt(job, index, counter);
      if (outcome === "sent") return true;
      if (outcome === "expired") await this.renew(job, [index]);
      await this.options.sleep(500 * 2 ** attempt);
    }
    return false;
  }

  private async attempt(job: SendJob, index: number, counter: Progress): Promise<"sent" | "expired" | "failed"> {
    const link = job.links.get(index);
    const file = job.files.get(index)!;
    if (!link) return "expired";
    try {
      await this.transport.put(link.url, file, link.content_type, (n) => counter.bytes(index, n));
    } catch (error) {
      counter.bytes(index, 0);
      return error instanceof SendError && error.status === EXPIRED ? "expired" : "failed";
    }
    job.session.markSent(index);
    counter.done(index, file.size);
    return "sent";
  }

  private async renewIfDue(job: SendJob): Promise<void> {
    const missing = [...job.files.keys()].filter((i) => !job.session.sent.has(i));
    const expires = Date.parse(job.session.data.expiresAt);
    const lacking = missing.some((i) => !job.links.has(i));
    if (missing.length && (lacking || expires - RENEW_MARGIN_MS <= this.options.now())) await this.renew(job, missing);
  }

  private async renew(job: SendJob, missing: number[]): Promise<void> {
    const fresh = await job.resign(missing);
    for (const f of fresh.files) job.links.set(f.index, f);
    job.session.setExpiry(fresh.expires_at);
  }
}

/** Counts files and bytes for the progress line. */
class Progress {
  private readonly inFlight = new Map<number, number>();
  private sentFiles: number;
  private sentBytes: number;
  private readonly total: number;
  private readonly bytesTotal: number;

  constructor(private readonly job: SendJob) {
    const files = job.session.data.files;
    this.sentFiles = job.session.sent.size;
    this.total = files.length;
    this.bytesTotal = files.reduce((sum, f) => sum + f.size, 0);
    this.sentBytes = files.reduce((sum, f, i) => sum + (job.session.sent.has(i) ? f.size : 0), 0);
  }

  bytes(index: number, n: number): void {
    this.inFlight.set(index, n);
    this.report();
  }

  done(index: number, size: number): void {
    this.inFlight.delete(index);
    this.sentFiles += 1;
    this.sentBytes += size;
    this.report();
  }

  private report(): void {
    const flying = [...this.inFlight.values()].reduce((a, b) => a + b, 0);
    this.job.onProgress({ sent: this.sentFiles, total: this.total, bytesSent: this.sentBytes + flying, bytesTotal: this.bytesTotal });
  }
}
