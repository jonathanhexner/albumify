/** Files picked or dropped on the Albums page, handed to the upload screen across a client-side navigation (File
 * objects can't go in a URL). Taken once. */
let waiting: File[] | null = null;

export function handOff(files: File[]): void {
  waiting = files;
}

export function takeHandOff(): File[] | null {
  const files = waiting;
  waiting = null;
  return files;
}
