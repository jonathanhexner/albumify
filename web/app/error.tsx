"use client";
// Server words cannot be read here (client component), so the JSON is imported directly.
import Link from "next/link";
import { useEffect } from "react";

import words from "@/wording/en.json";

export default function ErrorPage({ error, reset }: { error: Error & { digest?: string }; reset: () => void }) {
  useEffect(() => {
    console.error("page failed", { digest: error.digest });
  }, [error]);
  return (
    <main className="problem">
      <p>{words.errors.unknown}</p>
      <button type="button" className="tap solid" onClick={reset}>{words.errors.retry}</button>{" "}
      <Link className="tap" href="/albums">{words.errors.home}</Link>
    </main>
  );
}
