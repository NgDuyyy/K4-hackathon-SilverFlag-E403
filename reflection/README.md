# Reflection cá nhân — mỗi người 1 file

🔲 **CẦN TỪNG THÀNH VIÊN TỰ VIẾT.** Đây là phần chấm riêng theo rubric reflection của khoá — không
ai viết hộ được, và theo "vibe-coding rule" (`README.md` gốc mục "Luật chung"), nếu bị hỏi tại
CP5/CP6 mà không giải thích được phần mình đứng tên thì phần đó 0 điểm.

## Mỗi thành viên tạo 1 file `[ten-hoac-ma-hv].md` trong thư mục này, gồm:

1. **Vai trò + phần mình làm** — trỏ cụ thể vào file/mục trong `spec.md` hoặc `codebase/` mà mình
   phụ trách (đối chiếu với bảng phân công ở `README.md` gốc).
2. **AI hỗ trợ thế nào** — cụ thể: dùng AI để làm gì trong phần việc của mình, quyết định nào là do
   mình tự đưa ra (không phải AI đề xuất).
3. **Một bài học từ case fail của chính nhóm** — ví dụ thật đã xảy ra trong quá trình làm, không
   phải bài học chung chung. Vài case fail có sẵn để tham khảo (chọn case liên quan tới phần việc
   của mình, hoặc dùng case khác nếu có):
   - `PdfPageCanvas.tsx` từng bị treo vô thời hạn ở "Rendering page…" vì worker `pdf.js` trỏ CDN
     ngoài, không chạy được trong môi trường mạng hạn chế — phát hiện được nhờ test bằng trình duyệt
     thật, không phải chỉ nhìn code.
   - Bộ nhận diện số trang ban đầu bỏ sót từ "slide" và cách nói "trang số N" — chỉ lộ ra khi test
     với câu hỏi tiếng Việt thật của người dùng thật, không phải test case tự nghĩ.
   - Có bug đã sửa nhưng lại gây bug mới ở bước sau (khi chỉnh scale render PDF theo cả chiều cao
     khiến slide bị co nhỏ đi) — bài học về việc phải test lại toàn diện sau mỗi lần sửa, không chỉ
     test đúng chỗ vừa sửa.
