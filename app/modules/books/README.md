# Mô-đun Books — Quản lý Sách, Giáo trình & Danh mục
- **GitHub username:** `linhdangggg`
- **Thành viên phụ trách:** Thành viên 2 — Hoài Linh
- **Nhánh Git:** `feat/hoailinh-books`
- **Phạm vi:** Quản lý đầu sách, bản sao sách (mã vạch), thể loại, tác giả, khoa chuyên ngành UED & tra cứu OPAC.


## 1. Nhiệm vụ được giao
Quản lý đầu sách, giáo trình, bản sao (mã vạch), thể loại, tác giả, khoa chuyên ngành, tra cứu sách OPAC.

## 2. Cấu trúc mô-đun (MVC)
| File | Vai trò |
|---|---|
| `models.py` | Lớp Model: toàn bộ câu lệnh SQL (PyMySQL) cho 6 bảng; dùng `get_db_connection()` của nhóm |
| `services.py` | Luật nghiệp vụ, kiểm tra dữ liệu, API cho TV3/TV4/TV5 |
| `controllers.py` | Blueprint `books_bp`: route, phân quyền, nhận/trả dữ liệu cho template |
| `app/templates/books/` | `list.html` (OPAC), `detail.html`, `title_form.html`, `catalog.html` |

## 3. Chức năng đã thực hiện
| # | Chức năng | Mô tả | Hàm / route chính |
|---|---|---|---|
| 1 | Quản lý đầu sách & giáo trình | Thêm, sửa, xóa; đánh dấu giáo trình; kiểm tra ISBN (10/13 số, không trùng), năm XB, số trang | `create_title`, `update_title`, `delete_title` · `/books/new`, `/books/<id>/edit` |
| 2 | Quản lý bản sao (mã cá biệt) | Thêm hàng loạt trong 1 giao dịch, mã vạch tự sinh `UED + 5 số đầu sách + 3 số thứ tự`; sửa vị trí kệ, giá bìa; xóa | `add_copies`, `update_copy`, `delete_copy` |
| 3 | In nhãn mã vạch | Mã vạch Code128 dạng SVG để dán lên sách | `/books/copies/<id>/barcode.svg` |
| 4 | Trạng thái bản sao | Sẵn sàng · Đang mượn · Giữ chỗ · Mất · Hư hỏng · Bảo trì; thủ thư chỉ đặt tay các trạng thái an toàn | `CopyStatus`, `change_copy_status_manual` |
| 5 | Quản lý danh mục | CRUD thể loại, tác giả, khoa; chặn trùng tên; chặn xóa khi còn sách liên quan | `save_catalog_item`, `delete_catalog_item` · `/books/catalog` |
| 6 | Tra cứu OPAC | Tìm theo nhan đề / tác giả / ISBN / NXB (không phân biệt hoa thường); lọc theo khoa, thể loại, giáo trình, còn sách để mượn; phân trang | `search_titles` · `/books/` |
| 7 | Chi tiết sách | Thông tin đầy đủ, danh sách bản sao, số bản còn lại | `/books/<id>` |
| 8 | Phân quyền | Mọi người tra cứu được; chỉ Admin/Thủ thư được thêm-sửa-xóa (tạm đọc `session["role"]`, sẽ dùng `role_required` của TV1 khi phần đăng nhập hoàn thiện) | `role_required("admin", "librarian")` |
| 9 | Bảo mật dữ liệu | Mọi truy vấn dùng tham số `%s` (chống SQL Injection); ký tự `%`, `_` trong ô tìm kiếm được thoát | `models._like` |
| 10 | Dữ liệu & kiểm thử | Script bảng MySQL, dữ liệu mẫu UED, 20 test (nghiệp vụ + route) | `database/books_schema.sql`, `seed_books.sql`, `tests/test_books.py` |

## 4. Quy tắc nghiệp vụ
- Không xóa đầu sách hoặc bản sao đang *đang mượn* / *giữ chỗ*.
- `borrowed`, `reserved` chỉ do phân hệ Mượn – Trả (TV3) cập nhật; thủ thư không đặt tay được.
- Mã vạch duy nhất, tăng dần theo từng đầu sách.
- Xóa đầu sách sẽ xóa luôn bản sao và liên kết tác giả (ON DELETE CASCADE).

## 5. Giao tiếp với mô-đun khác (`from app.modules.books import services`)
| Thành viên | Hàm dùng | Mục đích |
|---|---|---|
| TV3 – circulation | `get_copy_by_barcode(code)`, `count_available(title_id)`, `set_copy_status(copy_id, "borrowed"/"available"/"reserved")` | Quét mã vạch khi mượn/trả, đặt giữ chỗ |
| TV4 – penalties | `set_copy_status(copy_id, "lost"/"damaged")`; đọc `price` của bản sao | Tính tiền đền mất/hư sách |
| TV5 – reports | `catalog_summary()` | Số đầu sách, số bản theo trạng thái, theo khoa |
| API JSON | `GET /books/api/copies/<barcode>`, `GET /books/api/search?q=` | Giao diện quét mã / gợi ý tìm kiếm |

## 6. Cài đặt & chạy
```bash
pip install -r requirements.txt        # cần thêm python-barcode (in nhãn mã vạch) và pytest
copy .env.example .env                 # điền DB_PASSWORD (Windows; Mac/Linux dùng cp)
mysql -u root -p -e "CREATE DATABASE IF NOT EXISTS ued_library CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
mysql -u root -p --default-character-set=utf8mb4 ued_library -e "source database/books_schema.sql"
mysql -u root -p --default-character-set=utf8mb4 ued_library -e "source database/seed_books.sql"
python run.py                          # mở http://127.0.0.1:5000/books/
pytest tests/test_books.py -v          # dùng database riêng ued_library_test, không đụng dữ liệu thật
```