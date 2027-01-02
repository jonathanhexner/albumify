/** The developer view switch (spec-122 R12, decision 13) is kept in this cookie, read by server pages. Lives outside
 * the client component so server code gets the string itself (a value imported from a "use client" file is a
 * client reference on the server, not the value). */
export const DEV_COOKIE = "albumify_dev";

export function devViewOn(value: string | undefined): boolean {
  return value === "1";
}
