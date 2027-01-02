"use client";
/** The upload screen, in the browser only: it reads the saved upload from localStorage before its first paint. Until
 * it has loaded, an empty drop area holds its place so the page doesn't jump. */
import dynamic from "next/dynamic";

export const UploadScreen = dynamic(() => import("@/components/upload/UploadFlow").then((m) => m.UploadFlow), {
  ssr: false,
  loading: () => <div className="dropzone placeholder" aria-busy="true" />,
});
