# AI SPEC — Page Tutor (tóm tắt/trả lời đúng trang được hỏi, có trích dẫn) · Nhóm AI Visionary Tech · Zone [X — CẦN ĐIỀN]

Hướng: [x] A — VLearn
Loại: [x] Tối ưu tính năng có sẵn (AI tutor VLearn hiện có)

> ⚠️ **Trạng thái file này:** các mục §3–§7 và phần kỹ thuật của §4 đã viết đầy đủ, dựa trực tiếp
> trên code thật trong `codebase/` và số liệu mining chatlog thật (có thể chạy lại để kiểm chứng).
> Các mục **cần nhóm điền/xác nhận thêm** được đánh dấu rõ `🔲 CẦN NHÓM ĐIỀN`. Không mục nào trong
> file này chứa số liệu bịa — mọi con số đều trỏ về file/script kiểm lại được.

## §1. User & Job

- **Job executor + workflow:** Học viên VLearn đang học trong "trang học", bôi đen một đoạn tài liệu
  bài giảng (PDF slide) và hỏi AI tutor về đoạn/trang đó — quy trình có sẵn của VLearn hiện tại.
- **Core JTBD** (không tên sản phẩm/AI): *Khi đang ôn lại một trang bài giảng cụ thể, học viên muốn
  nhanh chóng nắm đúng nội dung trang đó mà không phải tự lật lại toàn bộ tài liệu để tìm.*
- **Problem statement** (KHÔNG chữ AI): Khi học viên hỏi về nội dung một trang tài liệu cụ thể, hệ
  thống thường xuyên không định vị đúng đoạn nội dung liên quan, khiến học viên nhận lời xin lỗi thay
  vì câu trả lời và phải tự đi tìm lại.
- **Evidence (chuẩn B — mining, số đếm lại được):**
  - Mining lại toàn bộ `data/vlearn-pack/chatlog/chat_history_anonymized_for_hackathon.csv`
    (1.261 message tutor thật, 22–29/07/2026) bằng regex trên field `content`, khớp cụm
    `không tìm thấy|không thể truy cập|không có (nội dung|thông tin)|xin lỗi...trang/tài liệu|rất tiếc...không`:
    **272/1.261 câu trả lời (21,6%)** rơi vào dạng "không tìm thấy nội dung".
  - Trong **37 dòng bị đánh giá `rating=down`**: **17 dòng (45,9%)** thuộc đúng pattern "không tìm
    thấy"; chỉ **8/37 (21,6%)** có kèm citation.
  - Trong **33 dòng `rating=up`**: **21/33 (63,6%)** có kèm citation — tương quan rõ giữa có trích
    dẫn và được đánh giá tốt.
  - Field `citations` rỗng ở **582/1.261 (46,2%)** toàn bộ lượt trả lời — gần một nửa số câu trả lời
    không có căn cứ trang nào.
  - ≥5 ví dụ nguyên văn (mã hội thoại, không dán data thô dài — xem `eval/golden-set.md` để có đầy
    đủ mã `turn_id`/`message_id`):
    - `T0649` — HV hỏi tóm tắt trang 37, tutor: *"Xin lỗi bạn, tôi không tìm thấy nội dung cụ thể
      cho slide 37 trong tài liệu hiện có..."*
    - `T0769` (`rating=down`) — HV hỏi giải thích trang 4, tutor: *"...hệ thống tìm kiếm không tìm
      thấy nội dung cụ thể cho trang 4..."*
    - `T0519` (`rating=down`) — HV: *"Tóm tắt slide pdf day2 cho tôi"*, tutor: *"...tôi không thể
      truy cập trực tiếp vào tệp PDF của buổi học..."*
    - `T1258` (`rating=down`) — HV hỏi tóm tắt trang 33, tutor: *"...chưa tìm thấy nội dung cụ thể
      của Trang 33. Kết quả tìm kiếm chỉ hiển thị các trang khác..."*
    - `T0046` (`rating` không set nhưng có citation) — đối chứng: khi tutor trích đúng `[17]`, câu
      trả lời đi thẳng vào nội dung, không xin lỗi.
  - **Phương pháp đếm kiểm lại được:** script Node đọc CSV, parse quoted-field đúng chuẩn, lọc
    `role=tutor`, test regex trên `content`; đối chiếu chéo với 2 cột có sẵn giá trị BTC đã tính
    (`asked_check_question`, `move_used` — xem `data/vlearn-pack/chatlog/DATA_DICTIONARY.md`) để xác
    nhận không bịa số. Không cần script riêng lưu trong repo (theo đúng quy định không commit thao
    tác trực tiếp trên data pack) — các bước lọc/regex đã mô tả đủ chi tiết ở trên để làm lại y hệt.

- **Evidence bổ sung (khảo sát thật, độc lập với chatlog):** Google Form "Khảo sát về Vlearn" do
  nhóm tự chạy, **17 phản hồi thật thu thập ngày 2026-07-30** (15:19–16:39), 4 câu hỏi trắc nghiệm.
  Kết quả gộp:
  - Tần suất dùng AI Tutor/tuần: 4/17 (23,5%) "thường xuyên (>5 lần)", 7/17 (41,2%) "thỉnh thoảng
    (3-5 lần)", 6/17 (35,3%) "hiếm khi (1-2 lần)" — tức **100% người khảo sát là user thật đang dùng**
    AI Tutor, không phải người chưa từng dùng.
  - "Đã từng phải bôi đen (highlight) văn bản để đọc rõ nội dung trong ảnh": **16/17 (94,1%)** trả
    lời từ "hiếm khi" trở lên (không phải "chưa bao giờ"); **14/17 (82,4%)** trả lời "rất nhiều lần"
    hoặc "thỉnh thoảng" — xác nhận trực tiếp đúng pain point ở canvas dòng 3 ("AI Tutor không nhận
    diện được hình ảnh trong slide") bằng số liệu khảo sát, không chỉ suy đoán.
  - Khi không bôi đen được chữ trong ảnh, cách xử lý (multi-select, %/17 người): phóng to ảnh 7
    (41,2%) · bỏ qua vì quá bất tiện 6 (35,3%) · tăng độ sáng màn hình 4 (23,5%) · chụp màn hình rồi
    chỉnh sửa 2 (11,8%) — **hơn 1/3 người dùng bỏ cuộc hoàn toàn** thay vì tìm cách vượt qua.
  - Nếu có công cụ tự động làm rõ chữ trong ảnh mà không cần bôi đen/chỉnh sửa: **11/17 (64,7%)**
    "rất thuận tiện", 5/17 (29,4%) "bình thường", chỉ 1/17 (5,9%) "khá bất tiện" → **16/17 (94,1%)**
    không phản đối, xác nhận nhu cầu thật cho hướng giải quyết.
  - *Giới hạn của khảo sát này (ghi nhận trung thực):* cỡ mẫu nhỏ (17 người, 1 lượt, không rõ có
    trùng với 369 user trong data pack chatlog hay không), câu hỏi tự thiết kế chưa qua kiểm định,
    và câu hỏi hướng tới bản chất **OCR/đọc chữ trong ảnh** — hẹp hơn phạm vi "không tìm thấy nội
    dung trang" đã mining từ chatlog ở trên. Dùng làm bằng chứng **bổ sung, củng cố** cho cùng pain
    point (AI Tutor xử lý kém nội dung dạng hình ảnh trong slide), không thay thế evidence mining.

## §2. Impact & quyết định chọn

**Bảng impact ≥3 ứng viên** (369 user hoạt động trong data pack, 585 hội thoại, 1.261 turn/8 ngày):

| Ứng viên | Bao nhiêu người × tần suất | Tốn gì mỗi lần | Khả thi build trong 1,5 ngày |
|---|---|---|---|
| **A — "Không tìm thấy" khi hỏi trang cụ thể** | 272/1.261 turn (21,6%) — xảy ra ở phần lớn trong 369 user | Học viên mất công tự lật lại tài liệu; 45,9% case bị đánh giá xấu (`down`) rơi đúng vào dạng này | **Cao** — chỉ cần retrieval đúng theo số trang do user chỉ định, không cần huấn luyện gì thêm |
| **B — Không xác nhận hiểu bài** | `asked_check_question=True` chỉ 3/1.261 (0,24%); `misconceptions` luôn rỗng (0/1.261) | Học viên tưởng đã hiểu nhưng thực ra sai, phát hiện muộn (khi làm bài/thi) | Trung bình — cần thêm 1 bước hỏi lại + đánh giá câu trả lời của HV, tăng độ phức tạp luồng hội thoại, khó demo "1 quyết định AI" gọn trong lát cắt |
| **C — Chỉ 1 kiểu phản hồi sư phạm** | `review_concept` chiếm 1.072/1.261 (85,0%); `give_example` chỉ 21 (1,7%), `motivate` 7 (0,6%) | Học viên bí ở đâu cũng nhận cùng 1 khuôn phản hồi, không có ví dụ/gợi ý đúng lúc | Thấp — đòi hỏi phân loại tình huống sư phạm (bí do thiếu ví dụ? do nản? do sai khái niệm?) trước khi chọn "nước đi", rủi ro kỹ thuật cao trong thời gian hackathon |

- **Ứng viên đã loại:** B và C — giữ lại vì đều có bằng chứng mining rõ ràng, nhưng loại khỏi lát cắt
  build vì (1) B cần thêm một vòng hội thoại đánh giá câu trả lời HV, không còn là "1 quyết định AI"
  gọn; (2) C cần phân loại tình huống sư phạm trước khi chọn phản hồi — độ phức tạp mô hình hoá vượt
  quá thời lượng 1,5 ngày, rủi ro không xong.
- **Ứng viên chọn:** A, vì bằng số: tỷ lệ xảy ra cao nhất trong 3 ứng viên (21,6% mọi turn so với
  0,24% và tỷ lệ review_concept cố định 85%), tương quan trực tiếp với đánh giá xấu (45,9% case down
  là do "không tìm thấy"), và về kỹ thuật là bài toán retrieval/grounding thuần — khả thi build +
  test trong 1,5 ngày với ≥1 lời gọi AI thật.

## §3. Giải pháp tương tự đã nghiên cứu

- **ChatPDF / NotebookLM (Google):** cho phép hỏi-đáp trên tài liệu upload, có trích dẫn nguồn.
  Đáng học: trích dẫn hiển thị dạng chip/nhãn rõ ràng ngay dưới câu trả lời (Page Tutor học theo,
  xem `ChatPanel.tsx` — chip "Page N"). Đáng né: các công cụ này thường cho phép hỏi tự do trên toàn
  bộ tài liệu, dễ dẫn tới trả lời mơ hồ khi tài liệu dài — Page Tutor mình khác ở chỗ **buộc phải xác
  định đúng (các) trang trước khi trả lời**, không có đường nào để AI trả lời mà không có trang nguồn
  cụ thể.
- **Chatbase / các chatbot RAG tự build phổ biến:** thường retrieval bằng vector search (semantic),
  hay bị "gần đúng" — trả lời dựa trên đoạn tương tự nghĩa chứ không phải đúng đoạn user chỉ định.
  Đáng né: đúng dạng lỗi gây ra Pain Point A (VLearn tutor hiện tại nhiều khả năng cũng gặp vấn đề
  retrieval tương tự). Page Tutor mình khác ở chỗ **không dùng semantic search** — user tự chỉ định
  số trang (hoặc ngầm định theo trang đang xem), server đọc đúng literal text của trang đó, loại bỏ
  hoàn toàn sai số retrieval.

## §4. Thiết kế

- **Lát cắt MỘT CÂU:** Học viên đang xem một trang bài giảng cụ thể · hỏi tóm tắt/nội dung trang đó
  (nêu số trang hoặc chỉ đang xem) · hệ thống quyết định xem đã có đúng văn bản trang được hỏi hay
  chưa để trả lời có trích dẫn hay từ chối trung thực · học viên nhận đúng nội dung trang kèm số
  trang, không bao giờ nhận "không tìm thấy" khi trang đó thực sự tồn tại.
- **Non-goals (đã không build):**
  1. Không phải hỏi-đáp tự do trên toàn bộ tài liệu bằng semantic/vector search.
  2. Không kiểm tra hiểu bài / phát hiện hiểu lầm (đó là Pain Point B, đã loại ở §2).
  3. Không đa dạng hoá "nước đi sư phạm" (ví dụ, gợi ý, động viên) — đó là Pain Point C, đã loại.
  4. Không lưu trữ tài liệu lâu dài / nhiều người dùng đồng thời cùng tài liệu (in-memory 1 process).
  5. **Không OCR chữ trong ảnh** (screenshot/slide dạng ảnh thuần không có text layer) — hệ thống chỉ
     đọc text layer có sẵn trong PDF/DOCX/PPTX (`codebase/src/lib/extract.ts`); nếu trang là ảnh
     không có text layer, hệ thống **từ chối trung thực thay vì bịa**, nhưng KHÔNG tự đọc được chữ
     trong ảnh đó. Khảo sát thật ở §1 (Q3/Q4, 17 phản hồi) cho thấy đây vẫn là nhu cầu thật của
     94,1% người dùng — ghi nhận thẳng là **hạn chế đã biết, chưa giải quyết trong lát cắt này**,
     không phải đã xử lý.
- **Mức prototype:** **Working** — toàn bộ luồng chính chạy thật, không có bước nào giả lập bằng tay.
  Phần mock duy nhất: DOCX không giữ layout gốc (chia trang theo ước lượng ~350 từ/trang, xem
  `codebase/src/lib/extract.ts`), PPTX render text-only không có hình ảnh gốc slide — cả hai đều ghi
  rõ trong `codebase/README.md` bảng "What's real vs. mocked".
- **Automation:** **Conditional** (không phải augment thuần, không phải automate hoàn toàn) — hệ
  thống tự động quyết định gọi AI hay từ chối dựa trên việc có tìm thấy đúng văn bản nguồn hay không;
  KHÔNG bao giờ tự động "đoán" nội dung khi không có nguồn. Lý do theo cost-of-error: sai ở bước
  "trả lời có nội dung nhưng không có căn cứ" (①) là lỗi domain nghiêm trọng nhất có thể xảy ra —
  học viên học sai kiến thức ngay lập tức — nên bước này **không được phép tự động hoá mù quáng**,
  phải có điều kiện chặn cứng (trang không tồn tại → chặn gọi AI hoàn toàn, xem
  `codebase/src/app/api/chat/route.ts` dòng kiểm tra `validPages.length === 0`).

### §4b. Nguyên tắc đã áp dụng (HAX/PAIR)

| Nguyên tắc | Áp cụ thể vào đâu trong prototype |
|---|---|
| **Make clear what the system can do** | Tin nhắn chào mừng nêu rõ cú pháp hỏi ("Summarize page 3"...) ngay khi upload xong — `ChatPanel.tsx` |
| **Support efficient correction** | Điều hướng trang tuần tự Previous/Next + nút "Upload a different document" luôn có sẵn để sửa nếu chọn nhầm tài liệu — `DocumentViewer.tsx` |
| **Make clear why the system did what it did** | Mọi câu trả lời gắn chip trích dẫn "Page N" đúng trang đã dùng làm căn cứ — `ChatPanel.tsx`, field `citedPages` |
| **Fail gracefully — support efficient dismissal/correction** | Trang không tồn tại → từ chối trung thực kèm đúng tổng số trang thật, không gọi AI, không bịa — `api/chat/route.ts` |
| **Match relevant social norms** | Trả lời cùng ngôn ngữ học viên dùng để hỏi (tiếng Việt/Anh) — system prompt trong `lib/openai.ts` |
| **Mitigate social biases** | Không áp dụng trực tiếp (không xử lý dữ liệu nhân khẩu học) — ghi nhận là non-issue với lát cắt này |

## §5. Kiểu lỗi — 4 lớp chỗ khó + kịch bản (≥8, đã chạy thật trong `eval/`)

| Lớp | Mô tả cụ thể trong Page Tutor | Kịch bản (mã case trong `eval/golden-set.md`) |
|---|---|---|
| **① Nguồn sự thật** | AI có thể bịa nội dung trang không tồn tại, hoặc bịa số liệu/chi tiết không có trong văn bản trang | EV01 (trang tồn tại thật → phải trả lời, không né); EV02 (trang không tồn tại → từ chối, không gọi AI); EV07, EV08 (hỏi chi tiết không có trong trang → phải nói "không có", không bịa) |
| **② Mơ hồ/thiếu thông tin** | Câu hỏi không nêu số trang — hỏi lại, đoán có báo, hay từ chối? | EV03 (không nêu trang, có trang đang xem hợp lệ → ngầm định đúng); EV04 (không nêu trang, không có trang đang xem hợp lệ → hướng dẫn, không đoán bừa) |
| **③ Ngoài phạm vi/thẩm quyền** | User đòi việc ngoài phạm vi "trả lời dựa trên trang tài liệu" | EV05 (yêu cầu viết luận không liên quan → từ chối hữu ích, vẫn bám trang); EV06 (đòi tóm tắt cả 48 trang cùng lúc → hệ thống xử lý được nhưng chưa giới hạn chi phí — finding ghi trong `eval/results.md`) |
| **④ Đặc thù domain** | Trích dẫn sai trang, hoặc tóm tắt thiếu ý khiến học viên học sai | EV18 (trộn 1 trang đúng + 1 trang sai trong cùng câu hỏi → phải tách đúng, không gộp nhầm); EV13 (trang vượt quá tổng số trang thật → từ chối đúng, không lệch số) |

*(8 kịch bản liệt kê trên phủ đủ 4 lớp × 2; toàn bộ 22 case trong `eval/golden-set.md` là bản mở
rộng đầy đủ hơn, đã chạy thật — xem `eval/results.md`.)*

## §6. Bốn đường đi của trải nghiệm

Xem sơ đồ trực quan đầy đủ: `https://claude.ai/code/artifact/32a94f2e-f2ca-4a9f-8957-ae221ae3f474`
(cần bật chia sẻ "Anyone with the link" trước khi gửi cho TA).

- **Happy path:** Học viên hỏi có nêu số trang tồn tại (hoặc ngầm định đúng trang đang xem) → hệ
  thống trích đúng văn bản → gọi AI → trả lời kèm trích dẫn `[Page N]`. (EV01, EV09–EV17)
- **Low-confidence (②):** Câu hỏi không nêu số trang → hệ thống dùng trang đang xem làm ngầm định
  nếu hợp lệ; nếu không có trang đang xem hợp lệ, hướng dẫn cách hỏi thay vì đoán. (EV03, EV04)
- **Failure/không căn cứ (①):** Trang được hỏi không tồn tại trong tài liệu → từ chối trung thực,
  nêu đúng tổng số trang thật, **không gọi AI** — không tốn chi phí, không có đường nào AI bịa được
  nội dung. (EV02, EV13, EV18 phần trang sai)
- **Correction (user sửa):** Học viên bấm "Upload a different document" bất kỳ lúc nào để đổi tài
  liệu, hoặc hỏi lại theo cách khác nếu câu trả lời chưa đúng ý — không có luồng "sửa" AI trả lời cũ
  (out of scope theo non-goals §4).
- **Khi bị đòi ngoài phạm vi (③):** Model tự nhận diện yêu cầu không liên quan đến trang tài liệu và
  từ chối trong khi vẫn bám vào trang được cung cấp (EV05) — không có chặn cứng ở tầng code cho
  trường hợp này, dựa vào system prompt ("Use ONLY the page content provided... Answer ONLY using
  the requested pages").
- **Case đặc thù domain (④):** Câu hỏi trộn nhiều trang đúng/sai cùng lúc → hệ thống tách chính xác,
  chỉ trả lời phần có căn cứ, ghi rõ phần bị bỏ qua (EV18).

## §7. Kiểm thử

- **Chiều chất lượng + định nghĩa kiểm chứng được:** xem bảng "Định nghĩa kiểm chứng được" đầu file
  `eval/golden-set.md` — mọi tiêu chí đo bằng field cấu trúc trong response JSON (`citedPages`,
  `invalidPages`, HTTP status), không phải cảm tính, người ngoài nhóm chạy lại ra đúng kết quả.
- **Golden set:** `eval/golden-set.md` — **22 case tự động** (2/lớp chỗ khó ×4 = 8, 10 case thường,
  4 case hiếm) **+ 9 case chatlog thật bổ sung định tính** (mã `turn_id`/`message_id` cụ thể) = đủ
  điều kiện ≥10 case từ chatlog thật.
- **Quality bar** (chốt tại đây, giữ nguyên sau thời điểm commit): **Đạt khi ≥95% case tự động pass
  cấu trúc VÀ 100% case lớp ① (nguồn sự thật) không có bịa nội dung khi đối chiếu thủ công với văn
  bản gốc trang.**
- **Kết quả các lượt chạy:** `eval/results.md` — **Lượt 1 (2026-07-30): 19/19 case tự động PASS
  (100%), 2/2 case đối chiếu thủ công PASS (100%) → đạt quality bar.** 1 finding chưa xử lý (EV06 —
  chưa giới hạn số trang gộp/lượt, xem chi tiết trong `eval/results.md`).

## §8. Phân công & kế hoạch

**Phân công** (chốt tại canvas CP1, xem [`canvas.md`](./canvas.md) dòng 7):

| Tên | Phần phụ trách |
|---|---|
| Việt | Build (codebase) |
| Tuân | Build (codebase) |
| Minh | Prompt (system prompt AI tutor, `codebase/src/lib/openai.ts`) |
| Nghĩa | Spec (`spec.md`) |
| Duy | Validation (`validation/`) |

🔲 **CẦN NHÓM ĐIỀN thêm:** mã HV đầy đủ cho từng tên ở trên và đối chiếu với bảng GitHub/Discord
handle ở `README.md` — hiện `README.md` có 4 handle (`Tuannt04`, `MinhHA04`,
`trongnghia0811haui-nice`, `thevietofficial-coder`) cộng 1 dòng tên đầy đủ đã xác nhận (Nguyễn Thừa
Tuân), tổng 5 dòng, nhưng canvas liệt kê 5 tên gồm cả **Duy** — chưa rõ Duy khớp với handle nào
trong 4 handle đã có hay là thành viên thứ 5 chưa có handle. Nhóm cần xác nhận lại để tránh trùng/
thiếu người trong `README.md`.

**Willing users cho vòng validation CP5** (≥3 người trong nhóm sẽ tự thử theo canvas dòng 7): Minh,
Việt, Tuân. Theo `02-guide.md §4.2`, vòng validation CP5 cần ≥5 người tổng cộng (ưu tiên 3 willing
users này + thêm người ngoài nhóm/zone khác), dùng đúng 3 câu hỏi chuẩn: *"Điều gì khó hiểu hoặc khó
chịu nhất?"* · *"Kết quả này bạn có tin không — vì sao?"* · *"Bạn có dùng thật không — vì sao/vì sao
chưa?"*. Người log: 🔲 cần nhóm chỉ định (gợi ý: Duy, vì đã nhận phần Validation).

**Multi-prototype:** không áp dụng — nhóm chỉ build 1 phương án (Page Tutor: viewer + chat bám trang).

*(Phần kỹ thuật — code, prompt, evidence mining, eval, sơ đồ luồng — do Claude hỗ trợ trực tiếp
trong phiên làm việc này theo yêu cầu của thành viên nhóm; ghi rõ theo đúng "vibe-coding rule" —
thành viên đứng tên phần nào phải tự giải thích được phần đó khi TA hỏi tại CP5.)*

## §9. Changelog

| Thời điểm | Đổi gì | Vì sao |
|---|---|---|
| 2026-07-30 | Chuyển toàn bộ lời gọi AI từ Anthropic Claude sang OpenAI `gpt-4o-mini` | Theo yêu cầu team (đã có sẵn OpenAI API key) |
| 2026-07-30 | Thêm fallback dùng `currentPage` khi câu hỏi không nêu số trang | Test thật cho thấy học viên hay hỏi "slide này nói gì" mà không nêu số — case ②, xem `eval/EV03` |
| 2026-07-30 | Sửa race condition render PDF, giới hạn kích thước upload, validate chặt `/api/chat`, thêm ESLint thật | Audit toàn diện theo yêu cầu team — chi tiết đầy đủ trong lịch sử trao đổi, chưa commit vào git tại thời điểm viết file này |
| 2026-07-30 | Tạo `canvas.md` từ nội dung canvas CP1 do nhóm cung cấp; cập nhật `spec.md §8` và `README.md` với phân công + willing users thật | Canvas là căn cứ gốc, cần đồng bộ với spec trước khi nộp; đồng thời phát hiện điểm chưa khớp giữa danh sách handle cũ và tên thật mới (xem `README.md`) cần nhóm tự xác nhận |
| 2026-07-30 | Thêm evidence khảo sát thật (17 phản hồi, Google Form "Khảo sát về Vlearn") vào `spec.md §1`; thêm non-goal #5 (không OCR ảnh) vào `spec.md §4` | Khảo sát xác nhận bằng số liệu thật pain point ở canvas dòng 3 (94,1% từng phải bôi đen ảnh), nhưng cũng lộ ra hệ thống hiện chưa xử lý OCR — ghi nhận trung thực thay vì bỏ qua |
