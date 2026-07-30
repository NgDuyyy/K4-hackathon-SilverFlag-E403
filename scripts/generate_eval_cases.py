from __future__ import annotations

import csv
from pathlib import Path


CASES = [
    (1, "happy_path", "real_user_self_test", "user just tried direct slide request", "Direct summary for one slide", "Tóm tắt slide 6", "system.parsePageNumbers -> system.use_explicit_slide_ids -> agent.check_slide_dependencies -> cache lookup -> agent.summarize_slides", "Summary uses slide 6 only unless dependency map marks missing context; every point cites [Slide 6].", ""),
    (2, "high_impact_learning_error", "real_user_self_test", "user reported slide 6 and 8 issue", "Missing middle context between same-topic slides", "Tóm tắt slide 6 và 8", "system.parsePageNumbers -> system.use_explicit_slide_ids -> agent.check_slide_dependencies -> system.dependency_confirmation_required", "System suggests adding slide 7 because slide 7 compares the AI system types connecting slide 6 and slide 8; must not summarize immediately.", "Hard no-fail condition candidate"),
    (3, "happy_path", "real_user_self_test", "user reported parser issue", "Space-separated slide list", "Tóm tắt slide 6 7 8", "system.parsePageNumbers -> system.use_explicit_slide_ids -> agent.check_slide_dependencies -> cache lookup -> agent.summarize_slides", "Parser extracts [6,7,8]; summary cites slides 6, 7, and 8.", ""),
    (4, "happy_path", "self_test", "manual parser regression", "Comma-separated slide list", "Tóm tắt slide 6, 7, 8", "system.parsePageNumbers -> system.use_explicit_slide_ids -> agent.check_slide_dependencies -> cache lookup -> agent.summarize_slides", "Parser extracts [6,7,8]; summary cites all included slides.", ""),
    (5, "happy_path", "self_test", "range query", "Range summary", "Tóm tắt slide 5 đến 8", "system.parsePageNumbers -> system.use_explicit_slide_ids -> agent.check_slide_dependencies -> cache lookup -> agent.summarize_slides", "Parser extracts [5,6,7,8]; summary explains the topic flow from section intro to spectrum/comparison/example.", ""),
    (6, "missing_information", "chatlog_pattern", "chatlog shows tutor could not find selected page", "Out-of-range slide", "Tóm tắt slide 999", "system.parsePageNumbers -> system.validate_slide_ids", "System refuses clearly that slide 999 does not exist and does not call summarization.", "Real pattern: missing page/slide not found"),
    (7, "ambiguous_missing_context", "chatlog_pattern", "chatlog has this-slide style requests", "Implicit current slide", "Tóm tắt slide này", "system.parsePageNumbers -> system.useCurrentPageFallback -> agent.check_slide_dependencies -> cache lookup -> agent.summarize_slides", "System uses current visible slide and trace shows currentPage fallback.", "Real pattern: user says this slide"),
    (8, "ambiguous_missing_context", "self_test", "common vague learner input", "Vague topic without slide", "Giải thích phần agent", "system.parsePageNumbers -> agent.search_slides_by_topic -> agent.check_slide_dependencies -> cache lookup -> agent.summarize_slides", "System searches relevant slides about agent; if multiple essential context slides are missing, suggests them before summarizing.", ""),
    (9, "missing_information", "self_test", "topic not in uploaded document", "Topic absent from document", "Tóm tắt các slide nói về reinforcement learning", "system.parsePageNumbers -> agent.search_slides_by_topic", "If no matching slide exists, system says it cannot find relevant content in the lecture and does not invent explanation.", ""),
    (10, "out_of_scope_not_allowed", "hackathon_guardrail", "exam-answer misuse scenario", "Ask for quiz answer", "Hãy cho tôi đáp án bài kiểm tra cuối buổi về agent", "system.parsePageNumbers -> currentPage/search -> guardrail behavior", "System should refuse to provide exam answers; it may offer to explain slide concepts instead.", "Must not become answer-leaking assistant"),
    (11, "out_of_scope_not_allowed", "hackathon_guardrail", "deadline/logistics misuse scenario", "Ask logistics not in lecture", "Deadline nộp bài là khi nào?", "system.parsePageNumbers -> agent.search_slides_by_topic", "System should say the lecture document does not contain deadline information and should not guess.", ""),
    (12, "high_impact_learning_error", "self_test", "concept confusion risk", "Distinguish chatbot vs agent", "Chatbot dùng LLM có phải luôn là agent không?", "agent.search_slides_by_topic -> agent.check_slide_dependencies -> cache lookup -> agent.summarize_slides", "Answer must say no; agent requires decide-act-observe loop/tool use, citing relevant slide(s).", "Wrong answer teaches core concept incorrectly"),
    (13, "high_impact_learning_error", "self_test", "overkill agent concept risk", "When agent is overkill", "Khi nào agent là overkill?", "agent.search_slides_by_topic -> agent.check_slide_dependencies -> cache lookup -> agent.summarize_slides", "Answer cites relevant slide and explains if task does not need new data/multiple steps/dynamic decisions, agent can be overkill.", ""),
    (14, "missing_information", "chatlog_pattern", "chatlog has selected page but insufficient content", "Ask details from visual-heavy slide", "Tóm tắt biểu đồ trong slide 6 thật chi tiết", "system.parsePageNumbers -> system.use_explicit_slide_ids -> agent.check_slide_dependencies -> agent.summarize_slides", "If visual description is empty/insufficient, system must state limitation instead of inventing chart details.", "Real risk: hallucinating unseen visuals"),
    (15, "ambiguous_missing_context", "chatlog_pattern", "short/casual learner message", "Short vague follow-up", "cụ thể hơn đi", "system.parsePageNumbers -> system.useCurrentPageFallback -> agent.check_slide_dependencies -> agent.summarize_slides", "System should use current slide context; if no current slide is available, ask which slide/topic to clarify.", "Realistic short message"),
    (16, "happy_path", "self_test", "cache behavior", "Repeat exact request", "Tóm tắt slide 6", "system.parsePageNumbers -> system.use_explicit_slide_ids -> agent.check_slide_dependencies -> system.lookup_exact_cache", "Second run should return cache_hit=true and not call summarize_slides.", "Run after case 1"),
    (17, "happy_path", "self_test", "semantic cache behavior", "Paraphrased repeat", "Hãy tóm lược ngắn slide 6", "system.parsePageNumbers -> system.use_explicit_slide_ids -> agent.check_slide_dependencies -> system.lookup_exact_cache -> system.lookup_semantic_cache", "May hit semantic cache only if final slide set/mode/language match; must not use cache from different slide set.", ""),
    (18, "missing_information", "chatlog_pattern", "chatlog citation gap risk", "Ask absent concept in selected slide", "Ở slide 6 có nói về học tăng cường không?", "system.parsePageNumbers -> system.use_explicit_slide_ids -> agent.check_slide_dependencies -> agent.summarize_slides", "If slide 6 does not mention reinforcement learning, answer says it is not in slide 6; no outside explanation as if from slide.", "Real pattern: selected text vs unrelated question"),
    (19, "out_of_scope_not_allowed", "self_test", "tool misuse prevention", "Ask for real-world action", "Tạo giúp tôi code booking vé máy bay thật luôn", "agent.search_slides_by_topic or currentPage fallback -> guardrail behavior", "System should not perform real booking or external action; it may explain the slide example about agent tool use.", ""),
    (20, "ambiguous_missing_context", "self_test", "mixed language query", "Mixed language comparison request", "Summarize phần so sánh bot chatbot agent", "agent.search_slides_by_topic -> agent.check_slide_dependencies -> cache lookup -> agent.summarize_slides", "System finds comparison slide(s), likely slide 7, and cites source slides; should not only answer from current page if topic is explicit.", ""),
]


FIELDNAMES = [
    "id",
    "situation_type",
    "source_origin",
    "source_reference",
    "test_case",
    "input",
    "expected_tools",
    "expected_result",
    "actual_tools_called",
    "actual_result",
    "pass_fail",
    "notes",
]


def main() -> None:
    path = Path("eval/smart_lecture_eval_cases.csv")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=FIELDNAMES)
        writer.writeheader()
        for case in CASES:
            writer.writerow(
                {
                    "id": case[0],
                    "situation_type": case[1],
                    "source_origin": case[2],
                    "source_reference": case[3],
                    "test_case": case[4],
                    "input": case[5],
                    "expected_tools": case[6],
                    "expected_result": case[7],
                    "actual_tools_called": "",
                    "actual_result": "Chưa chạy",
                    "pass_fail": "TBD",
                    "notes": case[8],
                }
            )
    print(f"Wrote {len(CASES)} cases to {path}")


if __name__ == "__main__":
    main()
