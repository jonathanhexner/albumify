/** Uploads in the tester build (decision 30): the recorded feed cannot reach the album service, so an upload is
 * played through end to end. The photos never leave the device (see `SimulatedTransport`); `complete` makes an
 * album whose state walks queued -> staging -> running -> loading -> done over `seconds`, then shows the sample
 * trip's photos (the tester ribbon says so).
 *
 * A made album's id carries its start time and photo count (`sim-<t0>-<n>-<tag>`), so any server instance can
 * answer its state; the list of made albums and their names are kept in memory (like renames). */
import { ApiError } from "@/lib/errors";
import type { Album, FileSpec, Resigned, SignedFile, UploadComplete, UploadLimits, UploadTicket } from "@/lib/types";

export const SIM_PREFIX = "sim-";

/** Where each state ends, as a share of the whole simulated run. */
const STATE_ENDS: [string, number][] = [["queued", 0.1], ["staging", 0.35], ["running", 0.8], ["loading", 0.95]];
const JOB_STATUS: Record<string, string> = { queued: "queued", done: "succeeded" };

export function isSimulated(albumId: string): boolean {
  return albumId.startsWith(SIM_PREFIX);
}

interface Pending {
  name: string | null;
  files: FileSpec[];
}

interface Parsed {
  startedAt: number;
  n: number;
}

function parse(id: string): Parsed | null {
  const m = /^sim-([0-9a-z]+)-([0-9a-z]+)-[0-9a-z]+$/.exec(id);
  return m ? { startedAt: parseInt(m[1], 36), n: parseInt(m[2], 36) } : null;
}

export function stateAt(fraction: number): string {
  return STATE_ENDS.find(([, end]) => fraction < end)?.[0] ?? "done";
}

export interface SimulatorOptions {
  seconds: number;
  now: () => number;
  limits: UploadLimits;
  tag: () => string;
}

export class UploadSimulator {
  private readonly pending = new Map<string, Pending>();
  private readonly names = new Map<string, string | null>();
  private readonly made: string[] = [];

  constructor(private readonly options: SimulatorOptions) {}

  createUpload(files: FileSpec[], name: string | null): UploadTicket {
    const uploadId = `up-sim-${this.options.tag()}`;
    this.pending.set(uploadId, { name: name?.trim() || null, files });
    const bytes = files.reduce((sum, f) => sum + f.size, 0);
    return {
      upload_id: uploadId,
      n_photos: files.length,
      total_bytes: bytes,
      estimate: { runner: "simulated", upload_minutes: round1(bytes / (12 * 1024 * 1024) / 60), processing_minutes: round1(this.options.seconds / 60) },
      expires_at: this.expiry(),
      files: files.map((f, i) => this.link(uploadId, f, i)),
    };
  }

  resign(uploadId: string, missing: number[]): Resigned {
    const upload = this.upload(uploadId);
    const files = missing.filter((i) => upload.files[i]).map((i) => ({ ...this.link(uploadId, upload.files[i], i), index: i }));
    return { expires_at: this.expiry(), files };
  }

  completeUpload(uploadId: string, name: string | null = null): UploadComplete {
    const upload = this.upload(uploadId);
    const id = `${SIM_PREFIX}${this.options.now().toString(36)}-${upload.files.length.toString(36)}-${this.options.tag()}`;
    this.pending.delete(uploadId);
    this.names.set(id, name?.trim() || upload.name);
    this.made.unshift(id);
    console.info("tester upload made", { uploadId, albumId: id, photos: upload.files.length });
    return { job_id: id, status: "queued" };
  }

  /** The made albums, newest first (what the albums list adds to the recorded ones). */
  madeIds(): string[] {
    return [...this.made];
  }

  /** This month's albums and photos the made albums used (they count even once deleted, like the real service). */
  used(): { albums: number; photos: number } {
    return { albums: this.made.length, photos: this.made.reduce((sum, id) => sum + (parse(id)?.n ?? 0), 0) };
  }

  /** The made album as the service would answer it now; once done it takes the sample's photo counts. */
  album(id: string, sample: Album): Album {
    const p = parse(id);
    if (!p) throw new ApiError(404, "not_found");
    const fraction = Math.max(0, (this.options.now() - p.startedAt) / (this.options.seconds * 1000));
    const state = stateAt(fraction);
    const done = state === "done";
    const steps = sample.progress?.steps ?? [];
    const finished = done ? steps.length : Math.floor(Math.min(fraction, 1) * steps.length);
    return {
      ...sample,
      job_id: id,
      name: this.names.get(id) ?? null,
      status: JOB_STATUS[state] ?? "running",
      state,
      created_at: new Date(p.startedAt).toISOString(),
      n_photos: done ? sample.n_photos : p.n,
      n_picks: done ? sample.n_picks : 0,
      progress: {
        state,
        steps: steps.map((s, i) => ({ step: s.step, status: i < finished ? "completed" : i === finished ? "running" : "pending" })),
        done: finished,
        total: steps.length,
        fraction: done ? 1 : Math.round(Math.min(fraction, 1) * 1e4) / 1e4,
      },
      deleted_at: null,
      restore_until: null,
    };
  }

  private upload(uploadId: string): Pending {
    const upload = this.pending.get(uploadId);
    if (!upload) throw new ApiError(404, "not_found");
    return upload;
  }

  private link(uploadId: string, f: FileSpec, i: number): SignedFile {
    const type = this.options.limits.content_types[f.name.slice(f.name.lastIndexOf(".")).toLowerCase()];
    if (!type) throw new ApiError(415, "bad_type");
    return { name: f.name, url: `simulated:${uploadId}/${i}`, content_type: type };
  }

  private expiry(): string {
    return new Date(this.options.now() + this.options.limits.upload_url_minutes * 60_000).toISOString();
  }
}

function round1(x: number): number {
  return Math.round(x * 10) / 10;
}
