/** One upload from the picked files to the album, as the upload screen lives it (spec-122 R4):
 *
 *   pick -> (blocked) | sending -> (paused: some failed, retried when the connection is back)
 *                              -> (resume: a reload; the same photos are asked for again)
 *                              -> finishing -> made (the page opens the album's progress)
 *
 * Sending starts as soon as the files pass the checks: nothing counts until `complete`, and the cost line and Cancel
 * are on screen the whole time (mock v7 gap G8: no extra confirm). The album-service calls, storage, the browser's
 * saved state and the clock are injected, so this runs in unit tests. */
import { t } from "@/lib/copy";
import { UploadSession, Uploader, checkFiles, type Checked, type KeyValue, type PickedFile, type SendProgress, type Transport } from "@/lib/uploader";
import type { Estimate, FileSpec, Resigned, UploadComplete, UploadLimits, UploadTicket, Usage } from "@/lib/types";

export type Phase = "pick" | "blocked" | "sending" | "paused" | "resume" | "finishing" | "cancelled" | "error";

export interface RunView {
  phase: Phase;
  checked: Checked<PickedFile & Blob> | null;
  progress: SendProgress | null;
  failed: number;
  /** the saved upload a reload left behind, or the one being sent */
  session: UploadSession | null;
  /** files of a resumed upload that were not among the ones picked again */
  unmatched: number;
  error: string | null;
  name: string;
  /** the service's wait for sending and making, once the upload started */
  estimate: Estimate | null;
}

/** A server call's answer: the value, or the site's words for why not (never the service's). */
export type Answer<T> = { ok: true; value: T } | { ok: false; error: string };

export interface RunDeps {
  start(files: FileSpec[], name: string | null): Promise<Answer<UploadTicket>>;
  resign(uploadId: string, missing: number[]): Promise<Answer<Resigned>>;
  finish(uploadId: string, name: string | null): Promise<Answer<UploadComplete>>;
  store: KeyValue;
  transport: Transport;
  /** the album is made: remember the counts for its progress page, then open it */
  made(jobId: string, summary: MadeSummary): void;
  onChange(view: RunView): void;
  /** the wait between retries (tests: none) */
  sleep?: (ms: number) => Promise<void>;
}

export interface MadeSummary {
  chosen: number;
  refused: number;
  sent: number;
  minutes: number | null;
}

export const MADE_KEY = "albumify.made.";

/** "3-7 Jun 2025" from the files' dates (the browser's last-modified time, the date a phone gives a picked photo). */
export function tripName(files: PickedFile[]): string {
  if (!files.length) return "";
  const times = files.map((f) => f.lastModified).sort((a, b) => a - b);
  const fmt = (ms: number, opts: Intl.DateTimeFormatOptions) => new Intl.DateTimeFormat("en-GB", { ...opts, timeZone: "UTC" }).format(ms);
  const [first, last] = [times[0], times[times.length - 1]];
  const full = { day: "numeric", month: "short", year: "numeric" } as const;
  if (fmt(first, full) === fmt(last, full)) return fmt(first, full);
  const sameMonth = fmt(first, { month: "short", year: "numeric" }) === fmt(last, { month: "short", year: "numeric" });
  return sameMonth ? `${fmt(first, { day: "numeric" })}-${fmt(last, full)}` : `${fmt(first, { day: "numeric", month: "short" })} - ${fmt(last, full)}`;
}

export class UploadRun {
  private view: RunView;
  private files = new Map<number, Blob>();
  private links = new Map<number, { name: string; url: string; content_type: string }>();
  private cancelled = false;
  private minutes: number | null = null;
  private readonly uploader: Uploader;

  constructor(
    private readonly deps: RunDeps,
    private readonly limits: UploadLimits,
    private readonly usage: Usage | null,
  ) {
    this.uploader = new Uploader(deps.transport, deps.sleep ? { sleep: deps.sleep } : {});
    const session = UploadSession.load(deps.store);
    this.view = { phase: session ? "resume" : "pick", checked: null, progress: null, failed: 0, session, unmatched: 0, error: null, name: session?.data.name ?? "", estimate: null };
  }

  get state(): RunView {
    return this.view;
  }

  /** The user picked or dropped files: a new upload, or the same photos again for the saved one. */
  async choose(files: (PickedFile & Blob)[]): Promise<void> {
    if (this.view.session && this.view.phase === "resume") return this.resumeWith(files);
    const checked = checkFiles(files, this.limits, this.usage);
    const name = tripName(checked.accepted.map((a) => a.file));
    this.set({ checked, name, error: null, phase: checked.blocker ? "blocked" : "sending" });
    if (!checked.blocker) await this.begin(checked, name);
  }

  rename(name: string): void {
    this.set({ name });
  }

  retry(): Promise<void> {
    return this.view.session && this.view.phase === "paused" ? this.send(this.view.session) : Promise.resolve();
  }

  cancel(): void {
    this.cancelled = true;
    this.view.session?.clear();
    this.set({ phase: "cancelled", session: null });
  }

  startOver(): void {
    this.view.session?.clear();
    this.cancelled = false;
    this.set({ phase: "pick", session: null, checked: null, progress: null, unmatched: 0, error: null });
  }

  private async begin(checked: Checked<PickedFile & Blob>, name: string): Promise<void> {
    const specs = checked.accepted.map(({ file, contentType }) => ({ name: file.name, size: file.size, content_type: file.type || contentType }));
    const ticket = await this.deps.start(specs, name || null);
    if (!ticket.ok) return this.set({ phase: "error", error: ticket.error });
    this.minutes = ticket.value.estimate.processing_minutes;   // the wait the progress page shows
    this.set({ estimate: ticket.value.estimate });
    const session = new UploadSession({
      uploadId: ticket.value.upload_id, name: name || null, expiresAt: ticket.value.expires_at, sent: [],
      files: checked.accepted.map(({ file }) => ({ name: file.name, size: file.size, lastModified: file.lastModified })),
      chosen: checked.accepted.length + checked.refused.length, refused: checked.refused.length,
    }, this.deps.store);
    session.save();
    checked.accepted.forEach(({ file }, i) => this.files.set(i, file));
    ticket.value.files.forEach((f, i) => this.links.set(i, f));
    this.set({ session });
    await this.send(session);
  }

  private async resumeWith(files: (PickedFile & Blob)[]): Promise<void> {
    const session = this.view.session!;
    const matched = session.match(files);
    matched.forEach((file, i) => this.files.set(i, file));
    this.set({ unmatched: session.missing().length - matched.size });
    if (matched.size) await this.send(session);
  }

  private async send(session: UploadSession): Promise<void> {
    this.set({ phase: "sending", failed: 0 });
    const failed = await this.uploader.send({
      session, files: this.files, links: this.links,
      resign: async (missing) => unwrap(await this.deps.resign(session.uploadId, missing)),
      onProgress: (progress) => this.set({ progress }),
    }).catch(() => null);
    if (this.cancelled) return;
    if (failed === null) return this.set({ phase: "error", error: t("errors.upload_gone") });
    if (failed.length) return this.set({ phase: "paused", failed: failed.length });
    const unmatched = session.missing().length;
    if (unmatched) return this.set({ phase: "resume", unmatched });
    await this.finish(session);
  }

  private async finish(session: UploadSession): Promise<void> {
    this.set({ phase: "finishing" });
    const name = this.view.name.trim() || null;
    const done = await this.deps.finish(session.uploadId, name === session.data.name ? null : name);
    if (!done.ok) return this.set({ phase: "error", error: done.error });
    const d = session.data;
    session.clear();
    this.deps.made(done.value.job_id, { chosen: d.chosen, refused: d.refused, sent: d.files.length, minutes: this.minutes });
  }

  private set(part: Partial<RunView>): void {
    this.view = { ...this.view, ...part };
    this.deps.onChange(this.view);
  }
}

function unwrap<T>(answer: Answer<T>): T {
  if (!answer.ok) throw new Error(answer.error);
  return answer.value;
}

export function isSending(phase: Phase): boolean {
  return phase === "sending" || phase === "finishing";
}
