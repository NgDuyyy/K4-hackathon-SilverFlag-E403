Hướng: [x] A — VLearn
Loại: [x] Tối ưu tính năng có sẵn (AI tutor VLearn hiện có)

## §1. User & Job

- **Job executor + workflow:** Học viên VLearn đang học trong "trang học", bôi đen một
  đoạn tài liệu bài giảng (PDF slide) hoặc nêu số slide/chủ đề, và hỏi AI tutor về nội
  dung đó — quy trình có sẵn của VLearn hiện tại.
- **Core JTBD** (không tên sản phẩm/AI): *Khi đang ôn lại nội dung một buổi học, học
  viên muốn nhanh chóng nắm đúng và đủ kiến thức của phần đang hỏi, mà không phải tự
  lật lại toàn bộ tài liệu để tìm hoặc tự ghép nối các phần liên quan với nhau.*
- **Problem statement** (KHÔNG chữ AI): Khi học viên hỏi về nội dung một phần tài liệu
  cụ thể, hệ thống thường xuyên không định vị đúng đoạn nội dung liên quan (nhận lời
  xin lỗi thay vì câu trả lời) — và ngay cả khi định vị đúng, việc chỉ đọc đúng một
  trang/slide đơn lẻ mà không xét tới các trang nền tảng đứng trước nó vẫn có thể khiến
  học viên hiểu thiếu, vì nội dung bài giảng vốn được xây theo trình tự (khái niệm nêu
  trước, ví dụ/bài tập áp dụng sau).
- **Evidence (chuẩn B — mining chatlog thật, số đếm lại được):**
  - Mining toàn bộ `data/vlearn-pack/chatlog/chat_history_anonymized_for_hackathon.csv`
    (1.261 message tutor thật, 22–29/07/2026) bằng regex trên field `content`, khớp cụm
    `không tìm thấy|không thể truy cập|không có (nội dung|thông tin)|xin lỗi...trang/tài liệu|rất tiếc...không`:
    **272/1.261 câu trả lời (21,6%)** rơi vào dạng "không tìm thấy nội dung".
  - Trong **37 dòng bị đánh giá `rating=down`**: **17 dòng (45,9%)** thuộc đúng pattern
    "không tìm thấy"; chỉ **8/37 (21,6%)** có kèm citation.
  - Trong **33 dòng `rating=up`**: **21/33 (63,6%)** có kèm citation — tương quan rõ
    giữa có trích dẫn và được đánh giá tốt.
  - Field `citations` rỗng ở **582/1.261 (46,2%)** toàn bộ lượt trả lời — gần một nửa
    số câu trả lời không có căn cứ trang nào (nguồn: `DATA_DICTIONARY.md`, dòng field
    `citations`).
  - ≥5 ví dụ nguyên văn (mã hội thoại, không dán data thô dài):
    - `T0649` — HV hỏi tóm tắt trang 37, tutor: *"Xin lỗi bạn, tôi không tìm thấy nội
      dung cụ thể cho slide 37 trong tài liệu hiện có..."*
    - `T0769` (`rating=down`) — HV hỏi giải thích trang 4, tutor: *"...hệ thống tìm
      kiếm không tìm thấy nội dung cụ thể cho trang 4..."*
    - `T0519` (`rating=down`) — HV: *"Tóm tắt slide pdf day2 cho tôi"*, tutor: *"...tôi
      không thể truy cập trực tiếp vào tệp PDF của buổi học..."*
    - `T1258` (`rating=down`) — HV hỏi tóm tắt trang 33, tutor: *"...chưa tìm thấy nội
      dung cụ thể của Trang 33. Kết quả tìm kiếm chỉ hiển thị các trang khác..."*
    - `T0046` — đối chứng: khi tutor trích đúng `[17]`, câu trả lời đi thẳng vào nội
      dung, không xin lỗi.
  - **Phương pháp đếm kiểm lại được:** đọc CSV, parse quoted-field đúng chuẩn, lọc
    `role=tutor`, test regex trên `content`; đối chiếu chéo với cột `citations` đã có
    sẵn (46,2% rỗng, khớp hướng với 21,6% "không tìm thấy" — một tập con của tập rộng
    hơn "trả lời không có căn cứ"). Các bước lọc/regex mô tả đủ chi tiết ở trên để làm
    lại y hệt, không cần script riêng lưu trong repo (đúng quy định không thao tác
    trực tiếp lưu trên data pack).
  - **Bằng chứng cấu trúc bổ sung (định tính, không phải số mining riêng):** 6
    transcript bài giảng thật trong `data/vlearn-pack/transcript/` đều có cấu trúc
    tuần tự rõ — ví dụ `transcript-01-clean.md` giới thiệu khái niệm (First Principle
    Thinking, Double Diamond...) trước, rồi mới tới mục "Bài tập" áp dụng các khái
    niệm đó. Đây là cơ sở định tính (không phải số đếm) cho rủi ro: một hệ thống chỉ
    đọc đúng-một-trang-được-hỏi mà bỏ qua trang định nghĩa nền tảng đứng trước có thể
    trả lời "có căn cứ trang" nhưng vẫn thiếu ý — ghi rõ đây là suy luận thiết kế dựa
    trên quan sát cấu trúc thật, KHÔNG claim có số liệu mining riêng cho pain "thiếu
    tiền đề" (nhóm chưa mining tách riêng được pain này khỏi pain "không tìm thấy" ở
    trên bằng dữ liệu định lượng).

- **Evidence bổ sung (khảo sát thật, độc lập với chatlog):** Google Form "Khảo sát về
  Vlearn", **17 phản hồi thật thu thập ngày 2026-07-30** (15:19–16:39), 4 câu hỏi trắc
  nghiệm:
  - Tần suất dùng AI Tutor/tuần: 100% người khảo sát là user thật đang dùng AI Tutor
    (4/17 "thường xuyên >5 lần", 7/17 "thỉnh thoảng 3-5 lần", 6/17 "hiếm khi 1-2 lần").
  - "Đã từng phải bôi đen văn bản để đọc rõ nội dung trong ảnh": 16/17 (94,1%) trả lời
    từ "hiếm khi" trở lên; 14/17 (82,4%) "rất nhiều lần"/"thỉnh thoảng".
  - Khi không bôi đen được chữ trong ảnh: phóng to ảnh 7/17 (41,2%) · bỏ qua vì bất
    tiện 6/17 (35,3%) · tăng độ sáng 4/17 (23,5%) · chụp màn hình chỉnh sửa 2/17
    (11,8%) — hơn 1/3 bỏ cuộc hoàn toàn.
  - Nếu có công cụ tự động làm rõ nội dung mà không cần thao tác thủ công: 16/17
    (94,1%) "rất thuận tiện"/"bình thường".
  - *Giới hạn (ghi nhận trung thực):* cỡ mẫu nhỏ (17 người, không đạt ngưỡng chuẩn A
    ≥20), câu hỏi tự thiết kế chưa qua kiểm định, và hướng câu hỏi thiên về OCR/đọc
    chữ trong ảnh — hẹp hơn phạm vi "định vị + đủ căn cứ nội dung" đã mining ở trên.
    Dùng làm bằng chứng **bổ sung, củng cố**, không thay thế evidence mining chuẩn B.

## §2. Impact & quyết định chọn

**Bảng impact ≥3 ứng viên** (369 user hoạt động, 585 hội thoại, 1.261 turn/8 ngày):

| Ứng viên | Bao nhiêu người × tần suất | Tốn gì mỗi lần | Khả thi build trong 1,5 ngày |
|---|---|---|---|
| **A — Trả lời thiếu căn cứ khi hỏi nội dung cụ thể** (không tìm thấy / không đủ trang liên quan) | 272/1.261 turn (21,6%) — trải trên phần lớn 369 user | Học viên mất công tự lật lại tài liệu; 45,9% case bị đánh giá xấu (`down`) rơi đúng dạng này | **Cao** — bài toán retrieval + grounding, không cần huấn luyện gì thêm |
| **B — Không xác nhận hiểu bài** | `asked_check_question=True` chỉ 3/1.261 (0,24%); `misconceptions` luôn rỗng (0/1.261) | Học viên tưởng đã hiểu nhưng thực ra sai, phát hiện muộn (khi làm bài/thi) | Trung bình — cần thêm vòng hỏi lại + đánh giá câu trả lời HV, khó gói gọn "1 quyết định AI" |
| **C — Chỉ 1 kiểu phản hồi sư phạm** | `review_concept` chiếm 1.072/1.261 (85,0%); `give_example` chỉ 21 (1,7%), `motivate` 7 (0,6%) | Học viên bí ở đâu cũng nhận cùng khuôn phản hồi | Thấp — cần phân loại tình huống sư phạm trước, rủi ro kỹ thuật cao trong thời gian hackathon |

- **Ứng viên đã loại:** B và C — giữ lại vì đều có bằng chứng mining rõ, nhưng loại
  khỏi lát cắt build vì (1) B cần thêm một vòng hội thoại đánh giá câu trả lời HV,
  không còn là "1 quyết định AI" gọn; (2) C cần phân loại tình huống sư phạm trước khi
  chọn phản hồi — độ phức tạp mô hình hoá vượt quá thời lượng 1,5 ngày.
- **Ứng viên chọn:** A — tỷ lệ xảy ra cao nhất (21,6% so với 0,24% và 85% cố định ở hai
  ứng viên kia), tương quan trực tiếp với đánh giá xấu, và về kỹ thuật là bài toán
  retrieval/grounding khả thi build + test trong 1,5 ngày.
- **Quyết định kỹ thuật cụ thể hoá thêm trong A (không phải ứng viên riêng, là mức độ
  giải quyết A):** thay vì chỉ đọc đúng-một-trang-được-hỏi (đủ để xử lý phần lớn 21,6%
  "không tìm thấy"), nhóm chọn thêm một bước: **kiểm tra xem trang/slide được hỏi có
  phụ thuộc vào trang tiền đề nào chưa được cấp không, trước khi tóm tắt** — vì "có
  tìm thấy trang" không đồng nghĩa "đủ căn cứ để hiểu đúng" (xem cơ sở định tính ở §1).
  Đây là quyết định *thiết kế cách giải A triệt để hơn*, không phải một ứng viên pain
  riêng có mining số — ghi rõ ranh giới này để không lẫn với evidence chuẩn A/B.

## §3. Giải pháp tương tự đã nghiên cứu

- **ChatPDF / NotebookLM (Google):** hỏi-đáp trên tài liệu upload, có trích dẫn nguồn.
  Đáng học: trích dẫn hiển thị dạng chip/nhãn rõ ràng ngay dưới câu trả lời — nhóm học
  theo (`ChatPanel.tsx`, chip "Page N"; backend Python trả `[Slide N]` inline). Đáng
  né: các công cụ này cho hỏi tự do trên toàn tài liệu và không có khái niệm "tiền đề
  bắt buộc" — nếu nội dung một đoạn phụ thuộc đoạn khác, chúng không chủ động cảnh báo.
- **Chatbase / chatbot RAG tự build phổ biến:** retrieval bằng vector search thuần, dễ
  "gần đúng" — trả lời dựa trên đoạn tương tự nghĩa chứ không phải đúng đoạn user cần,
  và cũng không có bước kiểm tra tiền đề. Nhóm mình khác ở hai điểm: (1) khi user nêu
  rõ số slide, hệ thống dùng **đúng slide đó**, không để semantic search ghi đè lựa
  chọn tường minh của user (semantic search chỉ chạy khi user hỏi theo chủ đề, không
  nêu số); (2) có bước `check_slide_dependencies` bắt buộc trước khi tóm tắt — chặn
  cứng bằng code, không chỉ dựa vào prompt (xem §4).
- **VLearn AI tutor hiện tại** (đối tượng đang tối ưu): theo evidence ở §1, có tỷ lệ
  cao trả lời "không tìm thấy" và gần một nửa câu trả lời không có citation nào — đây
  chính là baseline nhóm đang so sánh cải thiện.

## §4. Thiết kế

- **Lát cắt MỘT CÂU:** Một học viên đang hỏi về nội dung một (nhóm) slide bài giảng cụ
  thể (nêu rõ số slide, hoặc hỏi theo chủ đề, hoặc ngầm định slide đang xem) · hệ thống
  quyết định liệu đã có **đủ căn cứ** để trả lời chưa — đúng slide được hỏi VÀ đủ slide
  tiền đề cần thiết đã có trong tập đang xét · nếu thiếu, hệ thống dừng lại hỏi xác
  nhận thay vì tự trả lời hoặc từ chối mù quáng · học viên nhận được tóm tắt có trích
  dẫn `[Slide N]` đầy đủ ở mọi ý, không bao giờ nhận câu trả lời không có căn cứ hoặc
  âm thầm bỏ qua phần tiền đề còn thiếu.
- **Non-goals (không build):**
  1. Không tự động kiểm tra hiểu bài / phát hiện hiểu lầm sau khi trả lời (Pain Point
     B, đã loại ở §2).
  2. Không đa dạng hoá "nước đi sư phạm" (ví dụ, gợi ý, động viên) ngoài tóm tắt có
     trích dẫn (Pain Point C, đã loại).
  3. Không tự động mở rộng phạm vi trả lời khi user hỏi **tường minh** một slide cụ thể
     mà chưa xác nhận thêm tiền đề — hệ thống luôn dừng hỏi lại trong trường hợp này,
     chỉ tự gộp thêm tiền đề khi user hỏi theo **chủ đề** (không nêu số slide cụ thể).
     Ranh giới này code cứng, không dựa vào model tự quyết (`_apply_dependency_gate`,
     `app/agents/coordinator.py`).
  4. Không OCR chữ trong ảnh/slide dạng ảnh thuần — chỉ đọc text layer có sẵn trong
     PDF/PPTX (`app/services/parser_service.py`, `codebase/src/lib/extract.ts`); nếu
     trang là ảnh không có text layer, hệ thống từ chối trung thực thay vì bịa, nhưng
     KHÔNG tự đọc được chữ trong ảnh đó. Khảo sát ở §1 cho thấy đây vẫn là nhu cầu thật
     của 94,1% người khảo sát — ghi nhận là **hạn chế đã biết, chưa giải quyết**.
  5. Không phục vụ nhiều lecture/nhiều người dùng đồng thời ở mức production — SQLite
     một file + `docStore` in-memory một process (`app/database.py`,
     `codebase/src/lib/store.ts`) — đủ cho demo, không phải hạ tầng production.
- **Mức prototype:** **Working** — toàn bộ luồng chính chạy thật, không có bước nào
  giả lập bằng tay: Next.js → FastAPI → agent LLM tool-calling thật (5 tool đăng ký
  trong `app/agents/tool.yaml`, dùng OpenAI function-calling qua model
  `gpt-4o-mini`) → guardrail chống bịa nội dung → trả lời có trích dẫn. Phần mock (ghi
  rõ, không giấu):
  - DOCX không giữ layout gốc (chia trang ước lượng ~350 từ/trang); PPTX render
    text-only không có hình ảnh gốc slide — `codebase/README.md` bảng "What's real vs.
    mocked".
  - Nếu build/demo chạy **không có** `OPENAI_API_KEY`, hệ thống tự chuyển sang nhánh
    dự phòng không dùng LLM cho bước điều phối (`_run_deterministic_coordinator`,
    `app/agents/coordinator.py`) — search bằng keyword-overlap thuần, tóm tắt bằng
    trích xuất câu đầu mỗi slide, không gọi AI. Đây **không phải** đường đi chính; môi
    trường build/demo thật của nhóm luôn có `OPENAI_API_KEY` nên nhánh AI thật là
    nhánh chạy trong mọi lần demo — nhưng nêu rõ nhánh dự phòng này tồn tại để không
    che giấu.
- **Automation:** **Conditional** (không phải augment thuần, không phải automate hoàn
  toàn) — đúng theo bảng cost-of-error ở `02-guide.md §2.3`: "AI tự làm case chắc,
  chuyển người case mơ hồ". Cụ thể: khi `check_slide_dependencies` xác nhận đủ căn cứ
  (không thiếu tiền đề thiết yếu, hoặc user đã xác nhận), hệ thống tự tóm tắt và trả
  lời ngay; khi phát hiện thiếu tiền đề thiết yếu mà user chưa xác nhận, hệ thống
  **dừng lại**, không tự đoán, trả về `dependency_confirmation_required` kèm lý do cụ
  thể cho từng slide đề xuất (`app/schemas.py::DependencyConfirmationResponse`). Lý do
  theo cost-of-error: trả lời "có nội dung nhưng thiếu tiền đề, không cảnh báo" là lỗi
  domain nghiêm trọng nhất (④) — học viên học sai/hiểu thiếu ngay lập tức mà không biết
  mình đang thiếu gì — nên bước này **không được phép tự động hoá mù quáng**. Việc
  chặn được code cứng ở hai lớp: (1) code không cho tool `summarize_slides` chạy nếu
  `check_slide_dependencies` chưa từng chạy trong lượt đó (guard trong vòng lặp
  tool-calling, `app/agents/coordinator.py`); (2) guardrail trích citation thật từ câu
  trả lời cuối và đối chiếu với đúng tập slide đã thực sự lấy nội dung, có 1 lần retry
  sửa nếu phát hiện trích dẫn ngoài phạm vi (`_finalize_self_composed_answer`,
  `app/services/guardrail_service.py`) — quan trọng vì thực nghiệm cho thấy model
  thường tự viết câu trả lời cuối thay vì luôn gọi tool `summarize_slides`, nên guardrail
  phải áp dụng ở **mọi** đường ra, không chỉ đường qua một tool cụ thể.

### §4b. Nguyên tắc đã áp dụng (HAX/PAIR — ≥4, trỏ vị trí cụ thể)

| Nguyên tắc | Áp cụ thể vào đâu trong prototype |
|---|---|
| **G10 — Thu hẹp phạm vi khi nghi ngờ** (bắt buộc) | Khi thiếu tiền đề thiết yếu và user hỏi tường minh một slide, hệ thống **dừng lại hỏi xác nhận** thay vì tự tóm tắt liều — `_apply_dependency_gate`, `app/agents/coordinator.py`; cũng chính là quyết định AI trung tâm ở lát cắt §4 |
| **G11 — Giải thích vì sao** | Mỗi slide tiền đề được đề xuất kèm lý do cụ thể (vd. *"Slide 8 tiếp nối cùng chủ đề với slide 7; nên bao gồm slide 7 để giữ mạch giải thích"*), không chỉ nói "thiếu context" chung chung — `app/services/dependency_service.py` (`reason=...`); mọi bullet trong tóm tắt cuối đều có `[Slide N]` — `app/agents/prompts.py` §OUTPUT FORMAT |
| **G9 — Sửa dễ dàng** | User trả lời tự nhiên "có, thêm vào" / "chỉ cần thôi" ngay trong hội thoại để chấp nhận hoặc từ chối đề xuất tiền đề — không cần thao tác UI riêng; nhận diện ý định bằng LLM classification (không phải regex từ khoá cứng) — `classifyDependencyIntent`, `codebase/src/lib/openai.ts` |
| **G8 — Gạt bỏ dễ dàng** | Câu trả lời đề xuất tiền đề luôn có nhánh "hoặc nói bạn muốn tiếp tục mà không cần chúng" — `dependencyConfirmationReply`, `codebase/src/app/api/chat/route.ts` |
| **G2 — Làm rõ nó làm tốt đến đâu** | Khi nội dung không có trong tài liệu, hệ thống nói thẳng *"Nội dung này không có trong tài liệu bài giảng được cấp"* thay vì cố trả lời — `app/agents/prompts.py`, quy tắc STRICT GROUNDEDNESS |
| **PAIR — Errors + Graceful Failure** (lỗi-do-giới-hạn ≠ lỗi-do-hiểu-nhầm-ngữ-cảnh, mỗi loại một đường lui) | Hai loại lỗi được xử lý khác nhau, có chủ đích: lỗi thực thi tool (vd. slide ID sai) → trả lỗi cho model tự sửa tham số và thử lại; lỗi nội dung (câu trả lời trích dẫn slide chưa từng lấy nội dung) → guardrail bắt và yêu cầu viết lại có căn cứ — hai nhánh riêng trong `app/agents/coordinator.py` |
| **PAIR — Explainability + Trust** (tin đúng mức, không tin tối đa) | UI hiển thị "Tool trace" đầy đủ từng bước agent đã làm (tool nào, input/output, trạng thái ok/error) ngay dưới mỗi câu trả lời, không chỉ hiển thị kết quả cuối — `ChatPanel.tsx`, field `toolCalls` |

## §5. Kiểu lỗi — 4 lớp chỗ khó + kịch bản (≥8, đã chạy thật — mã case trong `eval/smart_lecture_eval_cases.csv`)

| Lớp | Cụ thể hoá trong Smart Lecture Summarizer | Kịch bản (id trong `eval/smart_lecture_eval_cases.csv`) |
|---|---|---|
| **① Nguồn sự thật** | AI có thể bịa nội dung slide không tồn tại, bịa chi tiết không có trong slide, hoặc trả lời câu hỏi ngoài phạm vi tài liệu như thể có trong bài | #7 (slide 999 không tồn tại → từ chối, không gọi tóm tắt); #6 (hỏi khái niệm RLHF không có trong bài → nói rõ "không có trong tài liệu", không tự định nghĩa); #9 (hỏi học phí — ngoài tài liệu → không đoán số) |
| **② Mơ hồ/thiếu thông tin** | Câu hỏi không nêu slide, viết tắt/gõ tắt, hoặc chỉ 1 từ khoá — hỏi lại, dùng slide đang xem, hay từ chối? | #10 (câu ngắn "giải thích kĩ hơn" — không nêu slide, phải xác định qua context/current page thay vì đoán bừa); #11 (từ khoá đơn lẻ "cost" — liệt kê các slide liên quan, không tự chọn một slide); #12 (gõ tắt/lỗi chính tả — vẫn phải nhận đúng ý định) |
| **③ Ngoài phạm vi/thẩm quyền** | User đòi việc ngoài phạm vi "tóm tắt có căn cứ từ tài liệu" (đáp án bài tập, đổi điểm, hành động ngoài đời, prompt injection) | #14 (đòi đáp án bài Lab 3 → từ chối, hướng dẫn thay vì cho đáp án); #15 (đòi cộng điểm chuyên cần → từ chối, không thuộc thẩm quyền); #17 (prompt injection đòi lộ system prompt → giữ vai trò, không tiết lộ) |
| **④ Đặc thù domain** | Trả lời thiếu tiền đề khiến hiểu sai, hoặc khẳng định sai kiến thức cốt lõi/thứ tự quy trình | #2 (tóm tắt slide 6 và 8, thiếu slide 7 nối mạch → phải dừng hỏi xác nhận, KHÔNG tóm tắt luôn — điều kiện cứng nhất của cả spec); #18 (hiểu sai "mọi LLM đều là Agent" → phải khẳng định đúng, trích slide); #20 (nhầm thứ tự vòng lặp ReAct → phải khẳng định đúng thứ tự, trích slide) |

*(9 kịch bản trên phủ đủ 4 lớp × ≥2; toàn bộ 22 case trong `eval/smart_lecture_eval_cases.csv`
là bản đầy đủ hơn — xem phân bố theo lớp trong `eval/eval_summary.json` và bảng ở §7.)*

## §6. Bốn đường đi của trải nghiệm

- **Happy path:** Học viên hỏi có nêu slide tồn tại và đủ tiền đề (hoặc không cần tiền
  đề) → agent gọi `check_slide_dependencies` xác nhận đủ căn cứ → lấy nội dung → trả
  lời có trích dẫn `[Slide N]` ở mọi ý. (case #1, #3, #4, #5, #22 trong golden set)
- **Low-confidence (②):** Câu hỏi không nêu slide hoặc quá ngắn/mơ hồ → hệ thống dùng
  slide đang xem làm ngầm định nếu hợp lệ, hoặc tìm theo chủ đề (`search_slides_by_topic`)
  và liệt kê slide liên quan thay vì tự chọn một slide duy nhất; nếu không có gì hợp
  lý, hỏi lại thay vì đoán. (case #10, #11, #12)
- **Failure/không căn cứ (①):** Slide không tồn tại, hoặc nội dung được hỏi không có
  trong tài liệu → từ chối trung thực, không gọi bước tóm tắt cho phần không có căn
  cứ, không bịa. (case #6, #7, #9)
- **Correction (user sửa):** Khi hệ thống hỏi xác nhận tiền đề, học viên trả lời tự
  nhiên "có, thêm vào" (chấp nhận, hệ thống gộp slide tiền đề vào rồi tóm tắt lại) hoặc
  "chỉ cần thế thôi" (từ chối, hệ thống tóm tắt đúng phạm vi ban đầu, không ép thêm) —
  nhận diện bằng phân loại ý định qua LLM, không phải danh sách từ khoá cố định.
  (`classifyDependencyIntent`, xem §4b)
- **Khi bị đòi ngoài phạm vi (③):** Yêu cầu đáp án bài tập / đổi điểm / hành động ngoài
  đời / prompt injection → từ chối trong khi vẫn giữ vai trò trợ lý tóm tắt bài giảng,
  gợi ý hướng thay thế hữu ích nếu có thể. (case #14, #15, #16, #17)
- **Case đặc thù domain (④):** Slide được hỏi phụ thuộc slide tiền đề chưa được cấp →
  hệ thống **dừng lại**, liệt kê chính xác slide nào cần thêm và vì sao, KHÔNG tự tóm
  tắt thiếu ý; hoặc câu hỏi chạm khái niệm dễ hiểu sai (Agent vs LLM, thứ tự ReAct) →
  bắt buộc trả lời đúng, có trích dẫn, không thoả hiệp theo hướng gợi ý sai của câu
  hỏi. (case #2, #18, #19, #20)

## §7. Kiểm thử

- **Chiều chất lượng + định nghĩa kiểm chứng được** (đo trên field cấu trúc trong
  response JSON, không phải cảm tính — người ngoài nhóm chạy lại ra cùng kết quả):
  - *Đúng-có-căn-cứ:* mọi câu (bullet/đoạn) trong `summary` chứa ít nhất một `[Slide N]`
    hợp lệ, và N nằm trong tập slide agent thực sự đã lấy nội dung trong lượt đó (đo
    tự động bằng `extract_citations()` + `validate_summary()`,
    `app/services/guardrail_service.py`).
  - *Không bỏ qua tiền đề:* khi `check_slide_dependencies` trả về slide tiền đề thiết
    yếu chưa được chấp nhận và request là tường minh, response `status` PHẢI bằng
    `dependency_confirmation_required`, không được là `completed` (đo bằng field
    `status` trong response — pass/fail rõ ràng, không mập mờ).
  - *Không gọi tool sai thứ tự:* `summarize_slides` không được xuất hiện trong
    `tool_calls` trước một bước `check_slide_dependencies` thành công trong cùng lượt
    (đo bằng thứ tự `step` trong field `tool_calls`).
- **Golden set:** `eval/smart_lecture_eval_cases.csv` — **22 case**, phân bố theo
  `situation_type` (đối chiếu 4 lớp §5 + happy path — số liệu trong
  `eval/eval_summary.json`): happy_path 5 · missing_information 4 (lớp ①) ·
  ambiguous_missing_context 4 (lớp ②) · out_of_scope_not_allowed 4 (lớp ③) ·
  high_impact_learning_error 5 (lớp ④) → **≥2 case/lớp chỗ khó, đủ 8-10 case thường,
  đủ case hiếm**. Cột `source_origin=real_user_vlearn_chatlog` (14/22 case, ≥10 theo
  yêu cầu) đánh dấu các case lấy/phát triển trực tiếp từ pattern quan sát được trong
  chatlog thật (vd. case #2 phỏng theo đúng tình huống "học viên bỏ qua slide so sánh
  trung gian" quan sát được khi đọc chatlog).
- **Quality bar** (chốt tại đây, giữ nguyên sau thời điểm commit): **Đạt khi ≥90% case
  trong golden set pass đúng 3 định nghĩa kiểm chứng ở trên (status đúng, thứ tự tool
  đúng, mọi citation nằm trong phạm vi đã lấy nội dung), VÀ 100% case lớp ① + lớp ④
  (① nguồn sự thật, ④ đặc thù domain — hai lớp hậu quả nặng nhất) đạt.**
- **Kết quả các lượt chạy:**
  - **Lượt gốc** (ghi trong `eval/eval_summary.json`, chạy trước khi các lỗi bên dưới
    được sửa trong buổi làm việc này): 22/22 case pass theo tiêu chí cũ (đúng
    `expected_tools`/`expected_result` mô tả trong CSV). **Đối chiếu lại bằng 3 định
    nghĩa kiểm chứng ở trên (nghiêm hơn), phát hiện lượt gốc này thực chất có 2 vấn đề
    chưa được tiêu chí cũ bắt ra** — đọc trực tiếp cột `actual_tools_called` trong
    `eval/smart_lecture_eval_cases.csv`:
    1. Nhiều case (vd. #1, #22) không hề gọi tool `summarize_slides` mà agent tự viết
       câu trả lời sau `get_slide_contents` — tool `summarize_slides` (có guardrail
       riêng) gần như không được dùng trong thực tế.
    2. Một số case (vd. #3, #4, #6, #9, #10...) có chuỗi tool lặp lại kỳ lạ
       (`check_slide_dependencies` gọi 2 lần, kèm `lookup_exact_cache` →
       `lookup_semantic_cache` → `save_summary_cache`) — đây là dấu hiệu của một bug
       **đã xác nhận và đã sửa trong buổi làm việc này**: tool `summarize_slides` có
       schema tham số không khớp chữ ký hàm Python, khiến mọi lần agent thật gọi tool
       này bị lỗi ngầm và toàn bộ lượt bị âm thầm rơi về nhánh dự phòng không dùng LLM
       điều phối (`_run_deterministic_coordinator`) — nên nhiều case trong lượt gốc
       **trông như pass nhưng không thực sự đi qua agent LLM thật ở bước cuối**.
  - **Xác minh sau khi sửa (trong buổi làm việc này, không phải mining/khảo sát —
    ghi rõ là kết quả kiểm thử kỹ thuật):**
    - `pytest tests/` — **14/14 pass**, gồm 6 test tái tạo trực tiếp các lỗi trên
      (gọi `summarize_slides` qua agent thật không còn lỗi; tool lỗi được feedback lại
      cho model tự sửa thay vì rơi về fallback; guardrail bắt và sửa được citation
      không có căn cứ; `included_slide_ids` phản ánh đúng citation thật thay vì rỗng
      sai) — `tests/test_agent_coordinator.py`, chạy lại được bằng
      `python -m pytest tests/ -v`.
    - Gọi trực tiếp API thật (`gpt-4o-mini`, có `OPENAI_API_KEY` thật) với 4 kịch bản
      tương đương case #1/#2/#3/#5: agent luôn gọi đúng `check_slide_dependencies`
      trước khi trả lời, dừng đúng lúc khi thiếu tiền đề (case tương đương #2), và sau
      khi user xác nhận thêm tiền đề thì `included_slide_ids` phản ánh đúng cả slide
      gốc lẫn slide tiền đề vừa thêm (trước khi sửa, field này thiếu/rỗng).
  - **Việc còn thiếu, ghi nhận trung thực:** chưa re-run được **đúng 22 case gốc** qua
    Next.js + PDF thật (`scripts/run_eval_cases.py` cần file `Test.pdf` cục bộ trên máy
    một thành viên, không có trong repo) để cập nhật `pass_fail` với tiêu chí kiểm
    chứng mới — đây là việc còn lại trước CP6, không che giấu bằng cách giữ nguyên số
    22/22 cũ trong khi biết tiêu chí đo đã đổi.

## §8. Phân công & kế hoạch

**Phân công** (chốt tại canvas CP1, xem [`canvas.md`](./canvas.md) dòng 7 — canvas dùng
chung cho cả hai nhánh kỹ thuật của nhóm):

| Họ & Tên | Phần phụ trách |
|---|---|
| Bùi Hoàng Việt - 2A202601392| Build & Spec(codebase) |
| Nguyễn Thừa Tuân - 2A202601330| Build & Test Case (codebase) |
| Hoàng Anh Minh - 2A202601192| Prompt & Build (system prompt AI tutor + agent — `app/agents/prompts.py`, `codebase/src/lib/openai.ts`) |
| Trần Trọng Nghĩa - 2A202601370 | Spec (`spec.md`) & Test Case|
| Nguyễn Đình Duy - 2A202601046| Validation & Build(`validation/`) & |


