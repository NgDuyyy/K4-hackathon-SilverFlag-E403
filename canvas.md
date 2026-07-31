# Canvas — CP1 (chốt tại buổi gặp TA)

Scaffold Canvas 7 dòng theo `02-guide.md` §1.5. Nội dung chốt tại CP1, giữ nguyên làm căn cứ đối
chiếu với `spec.md` (spec là bản mở rộng chi tiết của canvas này, không được mâu thuẫn với canvas
đã chốt trừ khi có lý do ghi lại ở `spec.md §9 Changelog`).

| # | Mục | Nội dung |
|---|---|---|
| 1 | **Hướng** | Hướng A — VLearn (tối ưu AI tutor hiện có) |
| 2 | **Job executor** | Học viên đang đọc tài liệu trong buổi học |
| 3 | **Pain (một câu)** | AI Tutor không nhận diện được hình ảnh/slide → không tóm tắt được nội dung slide, không tra cứu hay giải đáp thắc mắc bằng AI Tutor được |
| 4 | **1-2 bằng chứng đầu tiên** | Quan sát trong quá trình sử dụng thực tế + khảo sát sinh viên đang dùng VLearn |
| 5 | **Lát cắt MỘT CÂU** | Một học viên đang đọc tài liệu trong buổi học → yêu cầu tóm tắt → AI trả về summary → trả về câu trả lời |
| 6 | **AI tự làm đến đâu + lý do** | AI Tutor tự trả lời sau khi scan được slide (PDF) — *lý do giới hạn*: nếu để AI tự suy diễn ngoài nội dung slide thật, trả lời sai sẽ làm học viên học sai kiến thức, nên giới hạn AI chỉ trả lời dựa trên đúng trang/slide đang xem hoặc được nêu rõ |
| 7 | **≥3 willing users + phân công** | Thử: Minh + Việt + Tuân · Build: Việt, Tuân · Prompt: Minh · Spec: Nghĩa · Validation: Duy |

## Ghi chú đối chiếu với `spec.md`

- Dòng 6 (AI tự làm đến đâu) chính là lý do kỹ thuật cho ràng buộc cốt lõi đã build trong
  `codebase/`: chatbot chỉ được trả lời dựa trên đúng trang tài liệu đang xem hoặc trang được nêu rõ
  trong câu hỏi, từ chối nếu không có căn cứ — xem `codebase/src/lib/openai.ts` (system prompt) và
  `spec.md §4`.
- Dòng 7 (phân công) đối chiếu với bảng phân công đầy đủ ở `README.md` — cần nhóm điền nốt mã HV/tên
  thật tương ứng với các tên/vai trò đã liệt kê ở đây (Minh, Việt, Tuân, Nghĩa, Duy).
- Dòng 7 (willing users) là căn cứ cho `validation/` — ≥2 trong số người thử ở CP5 phải là người đã
  khai ở đây (Minh, Việt, Tuân).
