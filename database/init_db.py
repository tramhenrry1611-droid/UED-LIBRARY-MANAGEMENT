"""Script khởi tạo bảng MySQL và tạo tài khoản mẫu để kiểm thử."""

import sys
from datetime import date, timedelta
from pathlib import Path

from werkzeug.security import generate_password_hash

BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR.parent))

from app import create_app
from app.db import get_db_connection


def _run_sql_file(cursor, path: Path) -> None:
    sql_text = path.read_text(encoding="utf-8")
    for statement in sql_text.split(";"):
        stmt = statement.strip()
        if stmt:
            cursor.execute(stmt)


def init_database() -> None:
    """Tạo database (nếu cần), chạy schema.sql, seed_ued.sql và tạo user mẫu."""
    app = create_app()
    with app.app_context():
        db_name = app.config["DB_NAME"]
        conn_server = get_db_connection(use_database=False)
        try:
            with conn_server.cursor() as cur:
                cur.execute(
                    f"CREATE DATABASE IF NOT EXISTS `{db_name}` "
                    "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
                )
            conn_server.commit()
        finally:
            conn_server.close()

        conn = get_db_connection(use_database=True)
        try:
            with conn.cursor() as cur:
                _run_sql_file(cur, BASE_DIR / "schema.sql")
                _run_sql_file(cur, BASE_DIR / "seed_ued.sql")

                demo_users = [
                    ("admin", "123456", "Quản trị viên Thư viện UED", "admin@ued.udn.vn", "admin"),
                    ("thuthu", "123456", "Thủ thư Nguyễn Thị Lan", "thuthu@ued.udn.vn", "librarian"),
                    ("gv001", "123456", "TS. Trần Văn Hùng", "tvhung@ued.udn.vn", "lecturer"),
                    ("sv001", "123456", "Lê Hoàng Minh", "21cntt001@ued.udn.vn", "student"),
                ]
                for username, raw_pw, full_name, email, role in demo_users:
                    cur.execute(
                        "INSERT IGNORE INTO users (username, password_hash, full_name, email, role) "
                        "VALUES (%s, %s, %s, %s, %s)",
                        (username, generate_password_hash(raw_pw), full_name, email, role),
                    )

                cur.execute("SELECT id FROM users WHERE username = 'sv001'")
                sv_row = cur.fetchone()
                cur.execute("SELECT id FROM faculties WHERE code = 'TIN'")
                tin_row = cur.fetchone()
                if sv_row and tin_row:
                    cur.execute(
                        "INSERT IGNORE INTO readers (user_id, reader_code, reader_type, faculty_id, class_name, phone) "
                        "VALUES (%s, %s, %s, %s, %s, %s)",
                        (sv_row["id"], "21CNTT001", "student", tin_row["id"], "21CNTT1", "0905123456"),
                    )
                    cur.execute("SELECT id FROM readers WHERE reader_code = '21CNTT001'")
                    reader_row = cur.fetchone()
                    if reader_row:
                        today = date.today()
                        cur.execute(
                            "INSERT IGNORE INTO library_cards (reader_id, card_number, issued_date, expiry_date, status) "
                            "VALUES (%s, %s, %s, %s, 'active')",
                            (reader_row["id"], "UED-2026-0001", today, today + timedelta(days=365)),
                        )

            conn.commit()
            print("Khoi tao CSDL ued_library thanh cong!")
        finally:
            conn.close()


if __name__ == "__main__":
    init_database()
