# Mô-đun Circulation — Mượn, Trả, Gia hạn & Đặt trước

- **Thành viên phụ trách:** Thành viên 3 — Trình
- **Nhánh Git:** `feat/trinh-circulation`
- **Phạm vi:** Lập phiếu mượn, trả sách, kiểm tra hạn mức SV/GV, gia hạn sách & đặt giữ chỗ online.

## Cài đặt cơ sở dữ liệu

Sau khi đã tạo các bảng `users`, `readers`, `book_titles` và `book_copies`, chạy
`database/circulation_schema.sql` trong đúng database của ứng dụng. Script chỉ tạo
thêm ba bảng `borrow_slips`, `borrow_details` và `reservations`; không thay đổi
schema hoặc dữ liệu đang có.

## Quy tắc lưu thông

- Sinh viên: tối đa 5 bản, thời hạn 14 ngày.
- Giảng viên: tối đa 10 bản, thời hạn 30 ngày.
- Gia hạn tối đa một lần; không gia hạn khi sách đang có yêu cầu giữ chỗ chờ/sẵn sàng.
- Tiền phạt quá hạn: 1.000 đồng cho mỗi ngày quá hạn.
- Khi có bản sao được trả, bản sao được cấp tự động cho yêu cầu giữ chỗ chờ lâu nhất.

Các câu SQL nằm trong `models.py`; xác thực và nghiệp vụ ở `services.py`; HTML
và AJAX/JSON ở `controllers.py`. Giao dịch tạo phiếu, trả sách và chuyển hàng đợi
đều rollback khi phát sinh lỗi.

## Kiểm thử

Từ thư mục gốc dự án, chạy `pytest tests/test_circulation.py -q` để kiểm tra các
quy tắc nghiệp vụ và đăng ký route. Bộ kiểm thử circulation dùng mock, không cần
kết nối MySQL; các kiểm thử `books` tiếp tục khởi tạo database test riêng thông
qua fixture `app`.
