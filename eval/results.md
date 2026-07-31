# Kết quả kiểm thử — Smart Lecture Summarizer

Golden set: [`smart_lecture_eval_cases.csv`](./smart_lecture_eval_cases.csv) — 22 case,
phân bố theo `eval_summary.json`. Quality bar (chốt tại `spec.md §7`): **≥90% case đạt
3 định nghĩa kiểm chứng được (status đúng · thứ tự tool đúng · mọi citation nằm trong
phạm vi đã lấy nội dung), và 100% case lớp ① + lớp ④ đạt.**

## Phân bố golden set theo lớp chỗ khó

| `situation_type` | Số case | Lớp taxonomy tương ứng (`01-de-bai.md`) |
|---|---:|---|
| happy_path | 5 | — (baseline) |
| missing_information | 4 | ① Nguồn sự thật |
| ambiguous_missing_context | 4 | ② Mơ hồ/thiếu thông tin |
| out_of_scope_not_allowed | 4 | ③ Ngoài phạm vi/thẩm quyền |
| high_impact_learning_error | 5 | ④ Đặc thù domain |
| **Tổng** | **22** | ≥2/lớp đạt |

Case lấy/phát triển từ pattern quan sát được trong chatlog thật
(`source_origin=real_user_vlearn_chatlog`): **14/22** (≥10 theo yêu cầu guide §2.6).

## Lượt 1 — ghi trong `eval_summary.json` (trước khi sửa bug agent trong buổi làm việc 2026-07-31)

- **22/22 case pass (100%)** theo tiêu chí gốc lúc đó: khớp `expected_tools` /
  `expected_result` mô tả trong CSV.
- **Đối chiếu lại bằng 3 định nghĩa kiểm chứng hiện tại (nghiêm hơn tiêu chí gốc),
  đọc trực tiếp cột `actual_tools_called` trong CSV, phát hiện 2 vấn đề tiêu chí gốc
  không bắt ra được** (chi tiết đầy đủ ở `spec.md §7` và `spec.md §9 Changelog`):
  1. Nhiều case agent không hề gọi tool `summarize_slides` — tự viết câu trả lời cuối
     ngay sau `get_slide_contents` (case #1, #22 là ví dụ rõ nhất — trace chỉ có
     `check_slide_dependencies -> get_slide_contents`).
  2. Nhiều case có trace lặp bất thường
     (`check_slide_dependencies` × 2 kèm `lookup_exact_cache -> lookup_semantic_cache
     -> save_summary_cache`) — dấu hiệu của bug **tool `summarize_slides` sai schema
     tham số** khiến agent LLM thật lỗi ngầm khi gọi tool này, và toàn bộ lượt âm thầm
     rơi về nhánh dự phòng không dùng LLM điều phối (`_run_deterministic_coordinator`).
     Case #3, #4, #6, #9, #10, #11, #12, #13, #14, #15, #16, #18, #19, #20, #21 đều có
     dấu hiệu này ở mức độ khác nhau.
- **Kết luận trung thực về lượt 1:** tỷ lệ pass 100% là **đúng theo tiêu chí đã đặt ra
  lúc đó**, nhưng tiêu chí đó chưa đủ chặt để phát hiện bug — nhiều case "pass" không
  thực sự đi qua agent LLM thật ở bước cuối như golden set kỳ vọng kiểm tra. Đây không
  phải số liệu bị chỉnh sửa hay che giấu — số 22/22 vẫn đúng với những gì đã đo tại thời
  điểm đó, chỉ là phép đo chưa đủ nghiêm; ghi nhận lại đầy đủ ở đây thay vì xoá.

## Xác minh sau khi sửa (2026-07-31, cùng buổi) — kiểm thử kỹ thuật, không phải mining/khảo sát

- **`pytest tests/` — 14/14 pass**, gồm 6 test tái tạo trực tiếp các lỗi trên và xác
  nhận đã sửa (chạy lại: `python -m pytest tests/ -v` từ thư mục gốc repo, cần
  `.venv` với `requirements.txt`):
  - Agent LLM thật gọi trọn vẹn `check_slide_dependencies -> summarize_slides` không
    còn lỗi (`test_llm_tool_calling_agent_completes_full_flow`).
  - Lỗi tool (vd. slide ID sai) được phản hồi lại cho model tự sửa thay vì làm sập cả
    lượt (`test_llm_tool_calling_agent_recovers_from_tool_error`).
  - Guard chặn `summarize_slides` nếu chưa `check_slide_dependencies` trong cùng lượt
    (`test_llm_tool_calling_agent_blocks_summarize_before_dependency_check`).
  - Guardrail bắt và sửa được câu trả lời tự viết có trích dẫn ngoài phạm vi
    (`test_llm_tool_calling_agent_self_composed_answer_retries_on_ungrounded_citation`).
  - Câu trả lời lỡ bị bọc code-fence được dọn sạch
    (`test_llm_tool_calling_agent_strips_stray_code_fence`).
  - `included_slide_ids` phản ánh đúng citation thật kể cả khi agent dùng
    `get_lecture_outline` (trước đây thường trả về rỗng sai)
    (`test_llm_tool_calling_agent_included_slide_ids_reflect_outline_driven_answer`).
- **Gọi API thật** (`gpt-4o-mini`, `OPENAI_API_KEY` thật, không mock) với 4 kịch bản
  tương đương case #1/#2/#3/#5 trong golden set: agent luôn gọi đúng
  `check_slide_dependencies` trước khi trả lời; dừng đúng lúc khi thiếu tiền đề (tương
  đương case #2 — không tóm tắt liều); sau khi user xác nhận thêm tiền đề,
  `included_slide_ids` phản ánh đúng cả slide gốc lẫn slide tiền đề vừa thêm (trước khi
  sửa, field này thiếu hoặc rỗng).

## Việc còn thiếu trước CP6

Chưa re-run được **đúng 22 case gốc** qua pipeline Next.js + PDF thật
(`scripts/run_eval_cases.py` cần file `Test.pdf` cục bộ trên máy một thành viên nhóm,
không có trong repo) để cập nhật cột `pass_fail` trong
`smart_lecture_eval_cases.csv` với 3 tiêu chí kiểm chứng mới. Việc đã làm (pytest +
gọi API thật trực tiếp) xác nhận cơ chế đã sửa đúng, nhưng chưa phải là lượt chạy lại
trọn vẹn cả 22 case gốc theo đúng golden set đã công bố — ghi nhận trung thực là việc
còn lại, không tự nhận đã hoàn tất.
