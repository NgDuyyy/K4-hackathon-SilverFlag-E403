/**
 * Extracts the set of page/slide numbers a chat message is asking about.
 * Supports English and Vietnamese forms:
 * - "page 3", "pages 2, 4, and 5", "p. 3"
 * - "slide 5", "slides 6 7 8", "slide 6 và 8"
 * - ranges such as "pages 2-5", "page 2 to 5", "trang 2 đến 5"
 */

const RANGE_WORD = `(?:-|–|to|đến)`;
const NUM = `(?:\\d+\\s*${RANGE_WORD}\\s*\\d+|\\d+)`;
const SEP = `(?:\\s*(?:,|&|\\+)\\s*(?:and\\s+|và\\s+)?|\\s+(?:and|và)\\s+|\\s+)`;
const PAGE_LIST_RE = new RegExp(
  `\\b(?:pages?|p\\.|trang|slides?)\\s*(?:số\\s+)?[:#]?\\s*(${NUM}(?:${SEP}${NUM})*)`,
  "gi"
);
const NUMBER_TOKEN_RE = new RegExp(
  `(\\d+)\\s*${RANGE_WORD}\\s*(\\d+)|(\\d+)`,
  "gi"
);

const MAX_RANGE_SPAN = 200;

export function parsePageNumbers(message: string): number[] {
  const pages = new Set<number>();
  const lower = message.toLowerCase();

  let match: RegExpExecArray | null;
  PAGE_LIST_RE.lastIndex = 0;
  while ((match = PAGE_LIST_RE.exec(lower)) !== null) {
    const listStr = match[1];
    NUMBER_TOKEN_RE.lastIndex = 0;

    let token: RegExpExecArray | null;
    while ((token = NUMBER_TOKEN_RE.exec(listStr)) !== null) {
      if (token[1] && token[2]) {
        const start = parseInt(token[1], 10);
        const end = parseInt(token[2], 10);
        if (start > 0 && end >= start && end - start < MAX_RANGE_SPAN) {
          for (let n = start; n <= end; n++) pages.add(n);
        }
      } else {
        const n = parseInt(token[3], 10);
        if (!Number.isNaN(n) && n > 0) pages.add(n);
      }
    }
  }

  return [...pages].sort((a, b) => a - b);
}

export function formatPageList(pages: number[]): string {
  if (pages.length === 0) return "";
  if (pages.length === 1) return `${pages[0]}`;
  return `${pages.slice(0, -1).join(", ")} and ${pages[pages.length - 1]}`;
}
