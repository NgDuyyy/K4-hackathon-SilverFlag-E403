# Validation — feedback log từ vòng user test

🔲 **CẦN NHÓM ĐIỀN.** File này KHÔNG được tạo hộ bằng dữ liệu giả — theo `01-de-bai.md` §5 và
`04-rubric.md` R6, feedback phải là **≥5 mẩu từ ≥5 người thật ngoài nhóm**, quote nguyên văn + tên/vai
thật, và trong đó **≥2 người phải là "willing user" đã khai từ CP1** (xem `spec.md §8`).

## Cách log (gợi ý cấu trúc — điền nội dung thật)

Với mỗi người test, ghi lại:

```markdown
### [Tên người test] — [vai trò, vd. "học viên K4"]
- Ngày test: [ngày]
- Câu hỏi 1 hỏi họ: [ví dụ "Bạn có tìm đúng trang mình cần không?"]
  - Trả lời: "[quote nguyên văn]"
- Câu hỏi 2: ...
- Câu hỏi 3: ...
- Vấn đề họ gặp phải (nếu có): ...
```

Dùng đúng 3 câu hỏi đã cam kết trong `spec.md §8` cho mọi người test, để so sánh được giữa các lượt.

## Sau khi có feedback thật

Thêm vào `spec.md §9 Changelog`: ghi rõ **≥1 thay đổi đã làm dựa trên feedback** (trỏ về đúng case/
tên người góp ý), hoặc nếu giữ nguyên thiết kế thì ghi rõ lý do căn cứ — cả hai đều được tính điểm
R6, miễn là có ghi nhận trung thực, không phải mọi feedback đều bắt buộc phải dẫn tới thay đổi code.
