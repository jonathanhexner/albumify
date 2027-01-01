/** Fill `{name}` placeholders in words the server handed to a client component (the client cannot read en.json). */
export function fill(template: string, vars: Record<string, string | number>): string {
  return template.replace(/\{(\w+)\}/g, (_, k: string) => String(vars[k] ?? ""));
}
