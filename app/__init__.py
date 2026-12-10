"""Khởi tạo Flask Application theo mô hình MVC chia theo mô-đun."""

from datetime import datetime
import pymysql
from flask import Flask, render_template, session

from app.config import Config
from app.db import get_db_connection
from app.modules.auth.controllers import auth_bp
from app.modules.books.controllers import books_bp
from app.modules.circulation.controllers import circulation_bp
from app.modules.penalties.controllers import penalties_bp
from app.modules.reports.controllers import reports_bp

_WEEKDAYS_VN = ["Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy", "Chủ Nhật"]

_FALLBACK_FACULTIES = [
    {"id": 1, "name": "Khoa Toán", "book_count": 1},
    {"id": 2, "name": "Khoa Tin học", "book_count": 2},
    {"id": 3, "name": "Khoa Vật lí", "book_count": 0},
    {"id": 4, "name": "Khoa Hóa học", "book_count": 0},
    {"id": 5, "name": "Khoa Sinh – Môi trường", "book_count": 0},
    {"id": 6, "name": "Khoa Giáo dục Chính trị", "book_count": 0},
    {"id": 7, "name": "Khoa Ngữ văn", "book_count": 0},
    {"id": 8, "name": "Khoa Lịch sử", "book_count": 0},
    {"id": 9, "name": "Khoa Địa lí", "book_count": 0},
    {"id": 10, "name": "Khoa Giáo dục Tiểu học", "book_count": 0},
    {"id": 11, "name": "Khoa Giáo dục Mầm non", "book_count": 0},
    {"id": 12, "name": "Khoa Tâm lý - Giáo dục", "book_count": 1},
    {"id": 13, "name": "Khoa Giáo dục Thể chất", "book_count": 0},
]

_FALLBACK_BOOKS = [
    {
        "id": 1,
        "isbn": "GT001",
        "title": "Giáo trình Nhập môn Công nghệ Phần mềm",
        "author": "Nguyễn Văn A",
        "publish_year": 2023,
        "category_name": "Giáo trình",
        "faculty_name": "Khoa Tin học",
        "shelf_location": "Tầng 2 - Kệ A1-01",
        "total_copies": 3,
        "available_copies": 3,
    },
    {
        "id": 2,
        "isbn": "GT002",
        "title": "Cơ sở dữ liệu MySQL và Ứng dụng Web",
        "author": "Trần Thị B",
        "publish_year": 2024,
        "category_name": "Giáo trình",
        "faculty_name": "Khoa Tin học",
        "shelf_location": "Tầng 2 - Kệ A1-02",
        "total_copies": 2,
        "available_copies": 2,
    },
]


def _load_home_showcase() -> tuple[list[dict], list[dict]]:
    """Tải danh sách khoa và giáo trình nổi bật từ MySQL (có dữ liệu mẫu dự phòng)."""
    try:
        conn = get_db_connection()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT f.id, f.name, COUNT(b.id) AS book_count
                    FROM faculties f
                    LEFT JOIN books b ON b.faculty_id = f.id
                    GROUP BY f.id, f.name
                    ORDER BY f.id
                    """
                )
                faculties = cur.fetchall()

                cur.execute(
                    """
                    SELECT b.id, b.isbn, b.title, b.author, b.publish_year,
                           b.shelf_location, b.total_copies, b.available_copies,
                           c.name AS category_name, f.name AS faculty_name
                    FROM books b
                    LEFT JOIN categories c ON c.id = b.category_id
                    LEFT JOIN faculties f ON f.id = b.faculty_id
                    ORDER BY b.id DESC
                    LIMIT 4
                    """
                )
                books = cur.fetchall()
            if faculties:
                return faculties, books or _FALLBACK_BOOKS
        finally:
            conn.close()
    except pymysql.MySQLError:
        pass
    return _FALLBACK_FACULTIES, _FALLBACK_BOOKS


def create_app(config_class: type[Config] = Config) -> Flask:
    """Tạo và cấu hình Flask app cùng 5 Blueprint mô-đun."""
    app = Flask(__name__)
    app.config.from_object(config_class)

    app.register_blueprint(auth_bp, url_prefix="/auth")
    app.register_blueprint(books_bp, url_prefix="/books")
    app.register_blueprint(circulation_bp, url_prefix="/circulation")
    app.register_blueprint(penalties_bp, url_prefix="/penalties")
    app.register_blueprint(reports_bp, url_prefix="/reports")

    @app.context_processor
    def inject_globals():
        now = datetime.now()
        date_vn = f"{_WEEKDAYS_VN[now.weekday()]}, {now.strftime('%d/%m/%Y')}"
        return {
            "current_user": session.get("user"),
            "current_date_vn": date_vn,
        }

    @app.route("/")
    def index():
        faculties, books = _load_home_showcase()
        return render_template("home.html", faculties=faculties, books=books)

    return app
