/** Trim, drop empty items and repeats (ignoring case), keep the first spelling. */
export function cleanList(items: string[]): string[] {
  const seen = new Set<string>();
  const result: string[] = [];

  for (const raw of items) {
    const item = raw.trim();
    const key = item.toLowerCase();

    if (item && !seen.has(key)) {
      seen.add(key);
      result.push(item);
    }
  }

  return result;
}

export function splitCommas(text: string): string[] {
  return cleanList(text.split(","));
}
