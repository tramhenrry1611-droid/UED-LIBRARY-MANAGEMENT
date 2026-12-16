# Hệ thống Quản lý Thư viện — Trường Đại học Sư phạm - Đại học Đà Nẵng (UED)

Dự án xây dựng theo mô hình **MVC (Model – View – Controller)** sử dụng **Python (Flask)** và cơ sở dữ liệu **MySQL**, tổ chức làm việc nhóm trên GitHub và triển khai lên Cloud Server.

## Phân công 5 thành viên theo mô-đun

| STT | Thành viên | Vai trò / Mô-đun | Thư mục phụ trách | Nhánh Git |
| :-: | :--- | :--- | :--- | :--- |
| 1 | Nhóm trưởng | Core MVC, Xác thực & Bạn đọc UED | `app/modules/auth/` | `feat/nhomtruong-auth` |
| 2 | Hoài Linh | Quản lý Sách, Giáo trình & Tra cứu | `app/modules/books/` | `feat/hoailinh-books` |
| 3 | Trình | Nghiệp vụ Mượn – Trả – Gia hạn – Đặt trước | `app/modules/circulation/` | `feat/trinh-circulation` |
| 4 | Ngân | Vi phạm, Phạt quá hạn & Thông báo | `app/modules/penalties/` | `feat/ngan-penalties` |
| 5 | Gia Linh | Dashboard, Thống kê, Báo cáo & Deploy Cloud | `app/modules/reports/` | `feat/gialinh-reports` |

## Cấu trúc thư mục MVC

```text
app/
├── __init__.py          # Khởi tạo Flask App & đăng ký 5 Blueprints
├── config.py            # Cấu hình ứng dụng & kết nối MySQL qua biến môi trường
├── templates/           # Lớp View (giao diện HTML chia theo từng mô-đun)
└── modules/             # Các mô-đun (mỗi mô-đun tách rõ models.py & controllers.py)
```

## Hướng dẫn chạy cục bộ (Local)

```bash
python -m venv venv
# Windows: venv\Scripts\activate  |  macOS/Linux: source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python run.py
```

## Liên kết triển khai (Cloud Server)

- **URL hệ thống:** *(Cập nhật link Render / Railway sau khi deploy)*
