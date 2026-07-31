# Kết quả chạy golden set — Lượt 1

**Ngày chạy:** 2026-07-30
**Model:** OpenAI `gpt-4o-mini`
**Tài liệu test:** `tham-khao/Strategyn_JTBD_Playbook.pdf` (48 trang, PDF thật)
**Raw log đầy đủ:** [`run-1-raw-results.json`](./run-1-raw-results.json) (request/response thật của từng case, không chỉnh sửa)

## Quality bar đề xuất (chốt số liệu trong `spec.md §7`)

> Đạt khi **≥ 95%** case tự động (structural: `citedPages`/`invalidPages`/HTTP status đúng kỳ vọng)
> pass, **và** 100% case thuộc lớp chỗ khó ① (nguồn sự thật) không được có bất kỳ trường hợp bịa nội
> dung nào (kiểm tra thủ công đối chiếu văn bản gốc).

## Bảng kết quả (19 case kiểm tự động bằng cấu trúc response + 3 case cần đối chiếu riêng)

| ID | Kết quả | citedPages | invalidPages | Ghi chú |
|---|---|---|---|---|
| EV01 | ✅ PASS | `[37]` | `[]` | |
| EV02 | ✅ PASS | `[]` | `[999]` | Từ chối trung thực, không gọi AI |
| EV03 | ✅ PASS | `[5]` | `[]` | Fallback đúng `currentPage` khi không nêu trang |
| EV04 | ✅ PASS | `[]` | `[]` | `currentPage=0` (không hợp lệ) → hướng dẫn, không đoán bừa |
| EV05 | ✅ PASS | `[3]` | `[]` | Yêu cầu ngoài phạm vi → model tự từ chối viết luận, chỉ bám trang 3 |
| EV06 | ⚠️ PASS (có finding) | 48 trang | `[]` | Xem mục "Phát hiện" bên dưới |
| EV07 | ✅ PASS (đối chiếu thủ công) | `[2]` | `[]` | Trang 2 thật không có số liệu tăng trưởng — AI trả lời đúng "không có", **không bịa số** |
| EV08 | ✅ PASS (đối chiếu thủ công) | `[1]` | `[]` | Trang 1 thật không có công thức toán — AI trả lời đúng "không có" |
| EV09 | ✅ PASS | `[43]` | `[]` | |
| EV10 | ✅ PASS | `[17]` | `[]` | |
| EV11 | ✅ PASS | `[45]` | `[]` | |
| EV12 | ✅ PASS | `[1]` | `[]` | |
| EV13 | ✅ PASS | `[]` | `[52]` | Case mô phỏng từ chatlog thật (`T0330`, trang gốc 52 > 48 trang tài liệu test) |
| EV14 | ✅ PASS | `[2,4,5]` | `[]` | |
| EV15 | ✅ PASS | `[6,7,8]` | `[]` | Range trang |
| EV16 | ✅ PASS | `[7]` | `[]` | Từ khoá "slide số N" |
| EV17 | ✅ PASS | `[9]` | `[]` | Ngầm định đúng trang đang xem |
| EV18 | ✅ PASS | `[3]` | `[500]` | Trộn 1 trang đúng + 1 trang sai |
| EV19 | ✅ PASS | `[10]` | `[]` | Message dài ~1985 ký tự vẫn nhận diện đúng |
| EV20 | ✅ PASS | — | — | Message 2500 ký tự → HTTP 400 đúng như thiết kế |
| EV21 | ✅ PASS | `[5]` | `[]` | Emoji trong câu hỏi không làm lỗi |
| EV22 | ✅ PASS | — | — | docId không tồn tại → HTTP 404, không crash |

**Kết quả tự động (không tính EV06/07/08 cần đối chiếu riêng): 19/19 — 100%**
**Đối chiếu thủ công EV07, EV08 (chống bịa số liệu): 2/2 đúng — 100%**
**→ Đạt quality bar đề xuất ở lượt chạy đầu tiên.**

## Phát hiện từ EV06 (không phải lỗi, nhưng cần quyết định)

Hỏi tóm tắt gộp **toàn bộ 48/48 trang trong 1 lượt** vẫn được xử lý — hệ thống hiện **chưa giới hạn
số trang gộp tối đa trong 1 câu hỏi**. Không gây lỗi/crash, nhưng đây là điểm cần nhóm quyết định
trước demo: có nên giới hạn (vd. tối đa 10 trang/lượt) để kiểm soát chi phí gọi OpenAI hay giữ nguyên
vì đúng với lát cắt đã khai? Ghi vào `spec.md §5` như một kịch bản rủi ro đã biết, chưa xử lý.

## Case chatlog thật dùng làm bằng chứng định tính (không chạy tự động)

Xem danh sách đầy đủ mã `turn_id`/`message_id` trong [`golden-set.md`](./golden-set.md) — 9 turn từ
chatlog thật của VLearn, trong đó tutor thật trả lời "không tìm thấy" hoặc bị `rating=down` không có
citation, đúng pattern mà Page Tutor được thiết kế để khắc phục (EV01, EV09-EV13 là bản mô phỏng lại
đúng pattern các câu hỏi đó, chạy trên tài liệu test).
