import assert from "node:assert/strict";
import { parsePageNumbers } from "../src/lib/pageParser.ts";

const cases = [
  ["Tóm tắt slide 6", [6], "single slide"],
  ["Tóm tắt slide 6 và 8", [6, 8], "Vietnamese conjunction"],
  ["Tóm tắt slide 6 7 8", [6, 7, 8], "space-separated slide list"],
  ["Summarize slides 6, 7, and 8", [6, 7, 8], "English comma list"],
  ["Tóm tắt trang 2 đến 5", [2, 3, 4, 5], "Vietnamese range"],
  ["Summarize pages 2-4", [2, 3, 4], "hyphen range"],
  ["Explain p. 3", [3], "p. shorthand"],
  ["Tóm tắt slide số 5", [5], "Vietnamese optional so"],
  ["Tóm tắt trang số 3", [3], "Vietnamese page so"],
  ["Compare slides 2 & 4", [2, 4], "ampersand separator"],
  ["Compare slides 2+4", [2, 4], "plus separator"],
  ["Tóm tắt slide 6 và slide 8", [6, 8], "repeated keyword"],
  ["Tóm tắt slide 6,8", [6, 8], "compact comma"],
  ["Use page 2 to 3 and page 7", [2, 3, 7], "multiple mentions"],
  ["Tóm tắt slides 001 002", [1, 2], "leading zeros"],
  ["Tóm tắt slide 5-3", [], "reversed range ignored"],
  ["Tóm tắt page 1-500", [], "overwide range ignored"],
  ["Tóm tắt slide hiện tại", [], "implicit current page path"],
  ["Tóm tắt slide 6 about 8 examples", [6], "do not eat later numbers"],
  ["slides: 6 7, 8 và 10", [6, 7, 8, 10], "mixed separators"],
];

let passed = 0;
for (const [input, expected, label] of cases) {
  const actual = parsePageNumbers(input);
  assert.deepEqual(actual, expected, `${label}: ${input}`);
  passed += 1;
}

console.log(`pageParser: ${passed}/${cases.length} cases passed`);
