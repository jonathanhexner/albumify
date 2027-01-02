// ut_Transport: a real PUT sends the exact signed content type and turns storage answers into SendError; the
// tester build's simulated send reports bytes up to the file's size (spec-122 R4).
import { describe, expect, it } from "vitest";

import { HttpTransport, SimulatedTransport, type XhrLike } from "@/lib/transport";
import { SendError } from "@/lib/uploader";

class FakeXhr implements XhrLike {
  static last: FakeXhr;
  upload = { onprogress: null as ((e: { loaded: number }) => void) | null };
  onload: (() => void) | null = null;
  onerror: (() => void) | null = null;
  status = 0;
  opened = "";
  headers: Record<string, string> = {};

  constructor(private readonly answer: number | "offline") {
    FakeXhr.last = this;
  }

  open(method: string, url: string) { this.opened = `${method} ${url}`; }
  setRequestHeader(name: string, value: string) { this.headers[name] = value; }
  send(body: Blob) {
    this.upload.onprogress?.({ loaded: body.size });
    if (this.answer === "offline") return this.onerror?.();
    this.status = this.answer;
    this.onload?.();
  }
}

const blob = new Blob([new Uint8Array(10)]);

describe("HttpTransport", () => {
  it("PUTs with the signed content type and reports the bytes", async () => {
    const bytes: number[] = [];
    await new HttpTransport(() => new FakeXhr(200)).put("https://r2/u", blob, "image/heic", (n) => bytes.push(n));
    expect(FakeXhr.last.opened).toBe("PUT https://r2/u");
    expect(FakeXhr.last.headers["Content-Type"]).toBe("image/heic");
    expect(bytes).toEqual([10]);
  });

  it("an expired link is a SendError 403; no network is status 0", async () => {
    await expect(new HttpTransport(() => new FakeXhr(403)).put("u", blob, "image/jpeg", () => {})).rejects.toEqual(new SendError(403));
    await expect(new HttpTransport(() => new FakeXhr("offline")).put("u", blob, "image/jpeg", () => {})).rejects.toMatchObject({ status: 0 });
  });
});

describe("SimulatedTransport", () => {
  it("sends nothing and counts the bytes up to the size, waiting by size", async () => {
    const waits: number[] = [];
    const bytes: number[] = [];
    await new SimulatedTransport(1000, async (ms) => { waits.push(ms); }).put("sim", blob, "image/jpeg", (n) => bytes.push(n));
    expect(bytes).toEqual([3, 5, 8, 10]);
    expect(waits.reduce((a, b) => a + b, 0)).toBeGreaterThanOrEqual(120);
  });
});
