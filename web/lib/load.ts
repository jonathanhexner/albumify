/** Server-side reads for the album pages: a 404 from the feed becomes the site's "not found" page. */
import { notFound } from "next/navigation";

import { ApiError } from "@/lib/errors";

export async function orNotFound<T>(read: Promise<T>): Promise<T> {
  try {
    return await read;
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) notFound();
    throw error;
  }
}
