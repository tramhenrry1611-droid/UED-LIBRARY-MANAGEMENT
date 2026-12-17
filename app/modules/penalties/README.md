# Mô-đun Penalties — Vi phạm, Phạt quá hạn & Thông báo

- **Thành viên phụ trách:** Thành viên 4 — Ngân
- **Nhánh Git:** `feat/ngan-penalties`
- **Phạm vi:** Phát hiện quá hạn, tính tiền phạt trễ/hư mất, khóa/mở thẻ vi phạm & gửi thông báo nhắc hạn.

## Cách hoạt động

`services.run_scan()` đọc thẳng `borrow_slips` / `borrow_details` (phiếu mượn của Circulation), không sửa code Circulation:

1. Chi tiết mượn chưa trả (`returned_at IS NULL`) có `due_date < hôm nay` → tạo/cập nhật dòng `penalties` (loại `overdue`,
   = số ngày × `FINE_PER_DAY`, mặc định 1.000đ, khớp với Circulation). Mỗi cuốn chỉ có 1 dòng (UNIQUE), quét lại không bị trùng.
2. Sách đã trả trễ: lấy `fine_amount` Circulation đã ghi lúc trả sách để tạo/chốt phiếu phạt + thông báo.
3. Nhắc sách sắp đến hạn (`DUE_SOON_DAYS`), nhắc quá hạn lần đầu rồi mỗi 7 ngày (`notifications.dedup_key`).
4. Quá hạn hơn `LOCK_AFTER_DAYS` ngày → khóa thẻ + thông báo.
5. Gửi email cho mọi thông báo chờ qua SMTP (`emailer.py`); gửi lỗi sẽ được thử lại ở các lần quét sau (trong 7 ngày).

Phiếu phạt chỉ được thu sau khi sách đã trả (vì tiền còn tăng theo ngày); sau khi trả, lần quét kế tiếp
(hoặc bấm nút "Quét quá hạn") sẽ chốt số tiền theo `fine_amount` rồi mới thu được.

## Tạo bảng

Chạy `database/penalties_schema.sql` sau `schema.sql`, `books_schema.sql`, `circulation_schema.sql`.

## Chạy quét hằng ngày

```bash
flask --app run scan-overdue            # quét + gửi email
flask --app run scan-overdue --no-email # chỉ quét
```
Đặt lệnh này vào cron / Render Cron Job (vd mỗi ngày 7h sáng), hoặc bấm nút "Quét quá hạn" ở trang Phạt.

## Cấu hình email

Điền `MAIL_*` trong `.env` (xem `.env.example`). Để trống `MAIL_SERVER` thì thông báo chỉ lưu trong hệ thống
(trạng thái "Chờ gửi"); khi điền vào, lần quét kế tiếp sẽ gửi bù các thông báo còn chờ trong 7 ngày gần đây.
Bạn đọc không có email thì thông báo vẫn lưu trong hệ thống (trạng thái "Không có email").
