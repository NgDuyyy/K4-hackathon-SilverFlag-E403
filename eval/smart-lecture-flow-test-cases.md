# Smart Lecture Summarizer Flow Test Cases

Use these 20 small cases after uploading a 10-15 slide demo lecture. Cases 1-12 target slide parsing and direct summarization; cases 13-20 target topic search, dependency confirmation, cache, and guardrails.

| # | Input | Expected Tool/Path | Expected Result | Why This Catches Bugs |
|---|---|---|---|---|
| 1 | `Tóm tắt slide 6` | parse slide IDs -> dependency -> summary | Uses only slide 6 unless dependency exists | Baseline direct slide flow |
| 2 | `Tóm tắt slide 6 và 8` | parse `[6,8]` -> dependency -> summary | Includes slides 6 and 8 | Catches Vietnamese `và` parser bug |
| 3 | `Tóm tắt slide 6 7 8` | parse `[6,7,8]` -> dependency -> summary | Includes slides 6, 7, 8 | Catches space-separated list bug |
| 4 | `Summarize slides 6, 7, and 8` | parse `[6,7,8]` | Includes slides 6, 7, 8 | English comma list |
| 5 | `Tóm tắt trang 2 đến 5` | parse range `[2,3,4,5]` | Includes all pages in range | Vietnamese range |
| 6 | `Summarize pages 2-4` | parse range `[2,3,4]` | Includes pages 2, 3, 4 | Hyphen range |
| 7 | `Explain p. 3` | parse `[3]` | Answers only page 3 | Abbreviated page syntax |
| 8 | `Tóm tắt slide số 5` | parse `[5]` | Answers slide 5 | Vietnamese optional `số` |
| 9 | `Tóm tắt slide 6 và slide 8` | parse two mentions | Includes slides 6 and 8 | Repeated keyword in one query |
| 10 | `Tóm tắt slide 6,8` | parse compact comma | Includes slides 6 and 8 | No whitespace after comma |
| 11 | `Tóm tắt slide hiện tại` | currentPage fallback | Uses visible slide only | Implicit current page behavior |
| 12 | `Tóm tắt slide 999` | validation | Refuses out-of-range slide | Invalid slide guardrail |
| 13 | `Giải thích bài tập ở slide 7` | dependency check | Suggests prerequisite slide if mapped | Dependency confirmation |
| 14 | `Tóm tắt slide 7`, then repeat with `include_dependencies=true` API | dependency -> summary | Includes slide 7 plus accepted deps | Confirmation continuation |
| 15 | `Tóm tắt các slide về inventory cost` | topic search -> dependency -> summary | Finds relevant slides by topic | Semantic/keyword search |
| 16 | `Tóm tắt các slide nói về supply chain risk` | topic search | Returns only same lecture slides | Lecture metadata filtering |
| 17 | Repeat case 1 exactly | exact cache | `cache_hit: true` | Exact cache |
| 18 | Repeat case 1 as `Hãy tóm lược ngắn slide 6` | semantic cache | Cache hit only if same final slide set | Safe semantic cache |
| 19 | Ask about visual-heavy slide | visual content path | Summary includes visual description if present | VLM enrichment path |
| 20 | Ask unrelated question: `Deadline nộp bài là khi nào?` | out-of-scope fallback | Refuses or says not in slide content | Grounding guardrail |
