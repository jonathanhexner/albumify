/** How one file reaches storage (spec-122 R4). The album service signs a PUT link per file; the browser sends the
 * photo straight to storage, never through the site.
 *   HttpTransport       a real PUT with the exact signed content type (XMLHttpRequest, for byte progress)
 *   SimulatedTransport  the tester build on recorded albums: nothing leaves the device; the wait is made up from
 *                       the file's size so the flow can be felt end to end (decision 30) */
import { SendError, type Transport } from "@/lib/uploader";

export interface XhrLike {
  upload: { onprogress: ((e: { loaded: number }) => void) | null };
  onload: (() => void) | null;
  onerror: (() => void) | null;
  status: number;
  open(method: string, url: string): void;
  setRequestHeader(name: string, value: string): void;
  send(body: Blob): void;
}

export class HttpTransport implements Transport {
  constructor(private readonly makeXhr: () => XhrLike = () => new XMLHttpRequest() as unknown as XhrLike) {}

  put(url: string, file: Blob, contentType: string, onBytes: (sent: number) => void): Promise<void> {
    return new Promise((resolve, reject) => {
      const xhr = this.makeXhr();
      xhr.open("PUT", url);
      xhr.setRequestHeader("Content-Type", contentType);
      xhr.upload.onprogress = (e) => onBytes(e.loaded);
      xhr.onload = () => (xhr.status >= 200 && xhr.status < 300 ? resolve() : reject(new SendError(xhr.status)));
      xhr.onerror = () => reject(new SendError(0));
      xhr.send(file);
    });
  }
}

/** Bytes a second the tester build pretends to send (a fast home line), and the shortest wait per file. */
export const SIMULATED_BYTES_PER_S = 12 * 1024 * 1024;
const MIN_MS = 120;
const TICKS = 4;

export class SimulatedTransport implements Transport {
  constructor(private readonly sleep: (ms: number) => Promise<void> = (ms) => new Promise((r) => setTimeout(r, ms))) {}

  async put(_url: string, file: Blob, _contentType: string, onBytes: (sent: number) => void): Promise<void> {
    const total = Math.max(MIN_MS, (file.size / SIMULATED_BYTES_PER_S) * 1000);
    for (let tick = 1; tick <= TICKS; tick += 1) {
      await this.sleep(total / TICKS);
      onBytes(Math.round((file.size * tick) / TICKS));
    }
  }
}
