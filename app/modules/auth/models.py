"""Lớp Model cho mô-đun Auth (User, Reader, LibraryCard)."""

from datetime import date, timedelta
from werkzeug.security import generate_password_hash

from app.db import get_db_connection


def get_user_by_username(username: str) -> dict | None:
    """Tìm tài khoản theo tên đăng nhập."""
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, username, password_hash, full_name, email, role, is_active "
                "FROM users WHERE username = %s",
                (username,),
            )
            return cur.fetchone()
    finally:
        conn.close()


def get_reader_profile(user_id: int) -> dict | None:
    """Lấy thông tin hồ sơ bạn đọc và thẻ thư viện của tài khoản."""
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT u.id AS user_id, u.username, u.full_name, u.email, u.role,
                       r.reader_code, r.reader_type, r.class_name, r.phone,
                       f.name AS faculty_name,
                       c.card_number, c.issued_date, c.expiry_date, c.status AS card_status
                FROM users u
                LEFT JOIN readers r ON r.user_id = u.id
                LEFT JOIN faculties f ON f.id = r.faculty_id
                LEFT JOIN library_cards c ON c.reader_id = r.id
                WHERE u.id = %s
                """,
                (user_id,),
            )
            return cur.fetchone()
    finally:
        conn.close()


def list_faculties() -> list[dict]:
    """Lấy danh sách các khoa của ĐH Sư phạm - ĐHĐN."""
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id, code, name FROM faculties ORDER BY name")
            return cur.fetchall()
    finally:
        conn.close()


def list_readers(keyword: str = "") -> list[dict]:
    """Liệt kê bạn đọc kèm trạng thái thẻ thư viện, hỗ trợ tìm theo tên hoặc mã."""
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            sql = """
                SELECT u.id AS user_id, u.username, u.full_name, u.email, u.role,
                       r.id AS reader_id, r.reader_code, r.reader_type, r.class_name, r.phone,
                       f.name AS faculty_name,
                       c.id AS card_id, c.card_number, c.issued_date, c.expiry_date,
                       c.status AS card_status
                FROM readers r
                JOIN users u ON u.id = r.user_id
                LEFT JOIN faculties f ON f.id = r.faculty_id
                LEFT JOIN library_cards c ON c.reader_id = r.id
            """
            params: tuple = ()
            if keyword.strip():
                like = f"%{keyword.strip()}%"
                sql += " WHERE r.reader_code LIKE %s OR u.full_name LIKE %s OR c.card_number LIKE %s"
                params = (like, like, like)
            sql += " ORDER BY r.id DESC"
            cur.execute(sql, params)
            return cur.fetchall()
    finally:
        conn.close()


def create_reader_account(
    username: str,
    password: str,
    full_name: str,
    email: str,
    reader_code: str,
    reader_type: str,
    faculty_id: int | None,
    class_name: str,
    phone: str,
) -> str:
    """Tạo tài khoản bạn đọc và cấp thẻ thư viện mới trong một giao dịch."""
    role = "lecturer" if reader_type == "lecturer" else "student"
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO users (username, password_hash, full_name, email, role) "
                "VALUES (%s, %s, %s, %s, %s)",
                (username, generate_password_hash(password), full_name, email or None, role),
            )
            user_id = cur.lastrowid

            cur.execute(
                "INSERT INTO readers (user_id, reader_code, reader_type, faculty_id, class_name, phone) "
                "VALUES (%s, %s, %s, %s, %s, %s)",
                (user_id, reader_code, reader_type, faculty_id, class_name or None, phone or None),
            )
            reader_id = cur.lastrowid

            today = date.today()
            card_number = f"UED-{today.year}-{reader_id:04d}"
            cur.execute(
                "INSERT INTO library_cards (reader_id, card_number, issued_date, expiry_date, status) "
                "VALUES (%s, %s, %s, %s, 'active')",
                (reader_id, card_number, today, today + timedelta(days=365)),
            )
        conn.commit()
        return card_number
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def toggle_card_status(card_id: int) -> str | None:
    """Đổi trạng thái thẻ giữa hoạt động (active) và bị khóa (locked)."""
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT status FROM library_cards WHERE id = %s", (card_id,))
            row = cur.fetchone()
            if not row:
                return None
            new_status = "locked" if row["status"] == "active" else "active"
            cur.execute("UPDATE library_cards SET status = %s WHERE id = %s", (new_status, card_id))
        conn.commit()
        return new_status
    finally:
        conn.close()


def extend_card_expiry(card_id: int, days: int = 365) -> date | None:
    """Gia hạn thẻ thư viện thêm 1 năm tính từ ngày hiện tại hoặc ngày hết hạn cũ."""
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT expiry_date FROM library_cards WHERE id = %s", (card_id,))
            row = cur.fetchone()
            if not row:
                return None
            base_date = max(row["expiry_date"], date.today())
            new_expiry = base_date + timedelta(days=days)
            cur.execute(
                "UPDATE library_cards SET expiry_date = %s, status = 'active' WHERE id = %s",
                (new_expiry, card_id),
            )
        conn.commit()
        return new_expiry
    finally:
        conn.close()
