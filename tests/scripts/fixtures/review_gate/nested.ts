// Fixture: control nesting 4 deep and one empty catch; braces in strings and comments do not count.
export function walk(rows: number[][]): number {
  const label = "{ if { for {";  // { not a block
  let n = 0;
  for (const row of rows) {
    if (row.length) {
      while (n < 10) {
        if (n % 2 === 0) {
          n += 1;
        } else if (n > 5) {
          n += 2;
        }
      }
    }
  }
  try {
    JSON.parse(label);
  } catch (e) {}
  return n;
}
