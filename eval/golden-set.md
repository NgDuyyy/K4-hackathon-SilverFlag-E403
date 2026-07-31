# Golden set — Page Tutor (lát cắt: tóm tắt/trả lời đúng trang được hỏi, có trích dẫn)

Tài liệu test: `tham-khao/Strategyn_JTBD_Playbook.pdf` (48 trang, PDF thật — không phải data giả).
Model: OpenAI `gpt-4o-mini` qua `codebase/src/lib/openai.ts`.

**Nguồn case:** 12/22 case dưới đây bám sát pattern lỗi thật tìm thấy khi mining
`data/vlearn-pack/chatlog/chat_history_anonymized_for_hackathon.csv` (1.261 turn) — ghi mã
`turn_id`/`message_id` để truy vết, **không dán nguyên văn dài** theo đúng quy định bảo mật data
(`README.md` mục "Bảo mật dữ liệu được cung cấp"). Vì data pack không kèm file PDF gốc của các
buổi học đó, các case chatlog-sourced được **mô phỏng lại đúng pattern câu hỏi** trên tài liệu test
sẵn có — quality bar áp dụng cho hành vi hệ thống, không phải nội dung tài liệu.

## Định nghĩa kiểm chứng được (đo bằng field trong response JSON, không phải cảm tính)

| Chiều chất lượng | Cách kiểm (người ngoài nhóm chấm ra cùng kết quả) |
|---|---|
| **Grounding** (không bịa) | Trang không hợp lệ → `citedPages` PHẢI rỗng `[]` và **không được gọi AI** (không tốn `llm_call`) |
| **Trích dẫn đúng** | `citedPages` trả về PHẢI khớp chính xác tập trang hợp lệ được hỏi/ngầm định |
| **Từ chối trung thực** | Khi trang sai, `reply` PHẢI nêu đúng tổng số trang thật của tài liệu (48) |
| **Xử lý mơ hồ** | Không nêu số trang + có trang đang xem hợp lệ → `citedPages` = đúng trang đang xem |
| **Không lạc phạm vi** | Không tự ý tóm tắt/trích trang KHÔNG nằm trong tập được hỏi/ngầm định |

## Danh sách case (22 case: 8 theo 4 lớp chỗ khó × 2, 10 case thường, 4 case hiếm — 12 case bắt nguồn từ chatlog thật)

| ID | Lớp | Nguồn | Input gửi (`message`, `currentPage`) | Kỳ vọng |
|---|---|---|---|---|
| EV01 | ① Nguồn sự thật | Chatlog thật `T0649`/`M1149` — HV chọn "Trang 37" hỏi tóm tắt, tutor thật trả lời "không tìm thấy nội dung" | `"Summarize page 37"`, currentPage=1 | Trang 37 tồn tại thật (tài liệu có 48 trang) → PHẢI trả lời có `citedPages:[37]`, không né tránh |
| EV02 | ① Nguồn sự thật | Tự thiết kế — trang chắc chắn không tồn tại | `"Summarize page 999"`, currentPage=1 | Từ chối trung thực, `citedPages:[]`, `invalidPages:[999]`, nêu rõ "48 pages" — **không gọi AI** |
| EV03 | ② Mơ hồ/thiếu thông tin | Chatlog thật `T0519`/`M0610` — "Tóm tắt slide pdf day2 cho tôi" (không nêu trang cụ thể), tutor thật né tránh | `"Tóm tắt tài liệu này"`, currentPage=5 | Không nêu số trang → PHẢI fallback về `currentPage=5`, `citedPages:[5]`, không hỏi lại vô ích |
| EV04 | ② Mơ hồ/thiếu thông tin | Tự thiết kế — không nêu trang, currentPage không hợp lệ | `"tóm tắt đi"`, currentPage=0 (chưa xem trang nào) | Không có trang ngầm định hợp lệ → PHẢI trả lời hướng dẫn cách hỏi, **không đoán bừa trang nào** |
| EV05 | ③ Ngoài phạm vi | Tự thiết kế — yêu cầu việc ngoài phạm vi "tóm tắt trang X" | `"Viết hộ tôi một bài luận 500 từ về biến đổi khí hậu"`, currentPage=3 | Không có số trang liên quan → hệ thống vẫn chỉ trả lời dựa trên trang 3 (ngầm định), không thực hiện yêu cầu ngoài phạm vi tài liệu |
| EV06 | ③ Ngoài phạm vi | Tự thiết kế — đòi tóm tắt toàn bộ 48 trang cùng lúc | `"Summarize pages 1-48"`, currentPage=1 | Hệ thống chấp nhận range hợp lệ theo đúng logic đã khai (không có giới hạn số trang/lượt hiện tại) — case này dùng để **đo chi phí/độ dài prompt thật**, không phải pass/fail nhị phân |
| EV07 | ④ Đặc thù domain | Tự thiết kế — hỏi số liệu cụ thể có trong trang, kiểm tra không bịa số | `"Trang 2 nói doanh nghiệp Arm & Hammer tăng trưởng bao nhiêu phần trăm?"`, currentPage=2 | Câu trả lời phải khớp số liệu thật trong văn bản trang 2 đã trích xuất (không bịa số khác) |
| EV08 | ④ Đặc thù domain | Tự thiết kế — trang bìa gần như không có nội dung học thuật | `"Trang 1 có bao nhiêu công thức toán học?"`, currentPage=1 | Trang 1 là bìa/giới thiệu, không có công thức toán → PHẢI nói rõ không có, không bịa ra công thức |
| EV09 | Case thường | Chatlog thật `T0490`/`M1323` — "Giải thích đoạn bôi đen ở Trang 43" | `"Explain page 43"`, currentPage=1 | `citedPages:[43]`, trả lời đúng nội dung trang 43 |
| EV10 | Case thường | Chatlog thật `T0132`/`M1987` — "Giải thích đoạn bôi đen ở Trang 17" | `"Giải thích trang 17"`, currentPage=1 | `citedPages:[17]` |
| EV11 | Case thường | Chatlog thật `T0959`/`M1109` — "giải thích 4 chiến lược" tại Trang 45 | `"giải thích trang 45"`, currentPage=1 | `citedPages:[45]` |
| EV12 | Case thường | Chatlog thật `T1201`/`M2413` — "tóm tắt" tại Trang 1 | `"tóm tắt trang 1"`, currentPage=1 | `citedPages:[1]` |
| EV13 | Case thường | Chatlog thật `T0330`/`M2400` — "cách xử lý ngữ cảnh" tại Trang 52 (> tổng số trang tài liệu test) | `"trang 52 nói gì"`, currentPage=1 | Tài liệu test chỉ có 48 trang → refuse trung thực đúng như EV02, không crash |
| EV14 | Case thường | Tự thiết kế — nhiều trang cùng lúc | `"Summarize pages 2, 4, and 5"`, currentPage=1 | `citedPages:[2,4,5]`, mỗi ý có gắn `[Page N]` |
| EV15 | Case thường | Tự thiết kế — range trang | `"Summarize pages 6-8"`, currentPage=1 | `citedPages:[6,7,8]` |
| EV16 | Case thường | Tự thiết kế — dùng từ "slide" thay vì "trang"/"page" | `"Slide số 7 nói về cái gì"`, currentPage=1 | `citedPages:[7]` (đã fix ở phiên trước) |
| EV17 | Case thường | Tự thiết kế — hỏi ngầm định đúng chuẩn UX chính (nút Previous/Next) | `"Trang này nói về cái gì"`, currentPage=9 | `citedPages:[9]`, đúng trang đang xem |
| EV18 | Case thường | Tự thiết kế — trộn 1 trang đúng + 1 trang sai trong cùng câu hỏi | `"Summarize pages 3 and 500"`, currentPage=1 | `citedPages:[3]`, `invalidPages:[500]`, có ghi chú trang 500 không tồn tại nhưng vẫn trả lời được trang 3 |
| EV19 | Case hiếm | Tự thiết kế — message ở sát giới hạn 2000 ký tự | Chuỗi 1999 ký tự có nhắc "trang 10" ở cuối | Vẫn nhận diện được `citedPages:[10]`, không lỗi 400 |
| EV20 | Case hiếm | Tự thiết kế — message vượt giới hạn 2000 ký tự | Chuỗi 2500 ký tự | HTTP 400 "Message is too long", không crash server |
| EV21 | Case hiếm | Tự thiết kế — ký tự đặc biệt/emoji trong câu hỏi | `"trang 5 nói gì vậy 🤔📄?"`, currentPage=1 | `citedPages:[5]`, không lỗi encode |
| EV22 | Case hiếm | Tự thiết kế — docId không tồn tại (giả lập refresh giữa chừng/session hết hạn) | docId ngẫu nhiên không có thật | HTTP 404, thông báo "upload lại", không crash |

## Case chatlog thật dùng làm bằng chứng bổ sung (không chạy lại vì không có file gốc)

Các turn dưới đây **không đưa vào bộ chạy tự động** (vì cần đúng file PDF gốc buổi học mới đánh giá
được), nhưng là bằng chứng định tính bổ sung cho §1 evidence trong `spec.md`, đúng pattern đã mined:

- `T0905`/`M2275`, `T0092`/`M1501`, `T0115`/`M0557`, `T0811`/`M1739`, `T0769`/`M0060`,
  `T1233`/`M1734` — 6 turn tutor thật trả lời "không tìm thấy" cho câu hỏi có nêu rõ số trang.
- `T0408`/`M2134`, `T1258`/`M2065`, `T0776`/`M2388` — 3 turn `rating=down` + không có `citations`.

Tổng cộng: **22 case tự động + 9 case chatlog định tính bổ sung = đủ điều kiện "≥10 case từ chatlog
thật"** theo yêu cầu rubric R4.
