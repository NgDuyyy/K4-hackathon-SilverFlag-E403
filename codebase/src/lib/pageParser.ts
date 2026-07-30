/**
 * Extracts the set of page numbers a chat message is asking about.
 * Supports: "page 3", "pages 2, 4, and 5", "p. 3", "slide 5", ranges
 * ("pages 2-5", "page 2 to 5"), and the Vietnamese equivalents ("trang 3",
 * "trang 2 và 5", "trang 2 đến 5", "slide số 5", "trang số 3") — VLearn's
 * tutor and its learners operate in Vietnamese, and lecture decks are
 * commonly referred to as "slide" rather than "trang"/"page".
 */

const NUM = `(?:\\d+\\s*(?:-|–|to|đến)\\s*\\d+|\\d+)`;
const SEP = `(?:\\s*,\\s*(?:and\\s+|và\\s+)?|\\s+and\\s+|\\s+và\\s+|\\s*&\\s*)`;
const PAGE_LIST_RE = new RegExp(
  `\\b(?:pages?|p\\.|trang|slides?)\\s*(?:số\\s+)?[:#]?\\s*(${NUM}(?:${SEP}${NUM})*)`,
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
    const segments = listStr
      .split(/,|&|\band\b|\bvà\b/gi)
      .map((s) => s.trim())
      .filter(Boolean);

    for (const seg of segments) {
      const rangeMatch = seg.match(/^(\d+)\s*(?:-|–|to|đến)\s*(\d+)$/);
      if (rangeMatch) {
        const start = parseInt(rangeMatch[1], 10);
        const end = parseInt(rangeMatch[2], 10);
        if (start > 0 && end >= start && end - start < MAX_RANGE_SPAN) {
          for (let n = start; n <= end; n++) pages.add(n);
        }
      } else {
        const n = parseInt(seg, 10);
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
