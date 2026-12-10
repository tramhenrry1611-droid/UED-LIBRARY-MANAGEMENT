"""Lớp Model cho mô-đun Auth (User, Reader & Thẻ thư viện trên bảng readers)."""

from datetime import date, datetime, timedelta
from werkzeug.security import generate_password_hash

from app.db import get_db_connection


def _to_date(value) -> date | None:
    """Chuẩn hóa giá trị ngày từ DB (date, datetime, str hoặc None) về kiểu date."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        return date.fromisoformat(value[:10])
    return None


def get_user_by_username(username: str) -> dict | None:
    """Tìm tài khoản theo tên đăng nhập."""
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, username, password_hash, full_name, role, is_active "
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
                SELECT u.id AS user_id, u.username, u.full_name, u.role,
                       r.id AS reader_id, r.reader_code, r.reader_type,
                       r.email, r.phone,
                       r.card_number, r.card_issued_date AS issued_date,
                       r.card_expiry_date AS expiry_date, r.card_status,
                       f.name AS faculty_name
                FROM users u
                LEFT JOIN readers r ON r.user_id = u.id
                LEFT JOIN faculties f ON f.id = r.faculty_id
                WHERE u.id = %s
                """,
                (user_id,),
            )
            return cur.fetchone()
    finally:
        conn.close()


def update_reader_profile(user_id: int, full_name: str, email: str, phone: str) -> None:
    """Cập nhật thông tin cá nhân của bạn đọc vào bảng users và readers."""
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE users SET full_name = %s WHERE id = %s",
                (full_name, user_id),
            )
            cur.execute(
                "UPDATE readers SET full_name = %s, email = %s, phone = %s WHERE user_id = %s",
                (full_name, email or None, phone or None, user_id),
            )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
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
    """Liệt kê bạn đọc kèm thông tin thẻ thư viện, hỗ trợ tìm kiếm."""
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            sql = """
                SELECT r.id AS reader_id, r.id AS card_id, r.user_id,
                       r.reader_code, r.reader_type, r.full_name,
                       r.email, r.phone,
                       r.card_number, r.card_issued_date AS issued_date,
                       r.card_expiry_date AS expiry_date, r.card_status,
                       f.name AS faculty_name,
                       u.username, u.role, u.is_active
                FROM readers r
                LEFT JOIN users u ON u.id = r.user_id
                LEFT JOIN faculties f ON f.id = r.faculty_id
            """
            params: list = []
            if keyword.strip():
                like = f"%{keyword.strip()}%"
                sql += (
                    " WHERE r.reader_code LIKE %s"
                    " OR r.full_name LIKE %s"
                    " OR r.card_number LIKE %s"
                    " OR u.username LIKE %s"
                )
                params.extend([like, like, like, like])
            sql += " ORDER BY r.id DESC"
            cur.execute(sql, tuple(params))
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
    class_name: str = "",
    phone: str = "",
) -> str:
    """Tạo tài khoản bạn đọc và cấp thẻ thư viện mới trong một giao dịch."""
    role = "lecturer" if reader_type == "lecturer" else "student"
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO users (username, password_hash, full_name, role, is_active) "
                "VALUES (%s, %s, %s, %s, 1)",
                (username, generate_password_hash(password), full_name, role),
            )
            user_id = cur.lastrowid

            today = date.today()
            expiry = today + timedelta(days=365)
            temp_card = f"UED-{today.year}-TMP-{user_id}"

            cur.execute(
                """
                INSERT INTO readers (
                    user_id, reader_code, reader_type, full_name, faculty_id,
                    email, phone, card_number, card_issued_date, card_expiry_date, card_status
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'active')
                """,
                (
                    user_id,
                    reader_code,
                    reader_type,
                    full_name,
                    faculty_id,
                    email or None,
                    phone or None,
                    temp_card,
                    today,
                    expiry,
                ),
            )
            reader_id = cur.lastrowid

            card_number = f"UED-{today.year}-{reader_id:04d}"
            cur.execute(
                "UPDATE readers SET card_number = %s WHERE id = %s",
                (card_number, reader_id),
            )
        conn.commit()
        return card_number
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def toggle_card_status(card_id: int) -> str | None:
    """Đổi trạng thái thẻ giữa hoạt động ('active') và bị khóa ('locked')."""
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT card_status FROM readers WHERE id = %s", (card_id,))
            row = cur.fetchone()
            if not row:
                return None
            new_status = "locked" if row["card_status"] == "active" else "active"
            cur.execute(
                "UPDATE readers SET card_status = %s WHERE id = %s",
                (new_status, card_id),
            )
        conn.commit()
        return new_status
    finally:
        conn.close()


def extend_card_expiry(card_id: int, days: int = 365) -> date | None:
    """Gia hạn thẻ thư viện thêm 365 ngày tính từ ngày hết hạn hiện tại hoặc hôm nay."""
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT card_expiry_date FROM readers WHERE id = %s", (card_id,))
            row = cur.fetchone()
            if not row:
                return None
            today = date.today()
            current_expiry = _to_date(row["card_expiry_date"])
            base_date = max(current_expiry, today) if current_expiry else today
            new_expiry = base_date + timedelta(days=days)
            cur.execute(
                """
                UPDATE readers
                SET card_expiry_date = %s,
                    card_status = IF(card_status = 'locked', 'locked', 'active')
                WHERE id = %s
                """,
                (new_expiry, card_id),
            )
        conn.commit()
        return new_expiry
    finally:
        conn.close()


def update_user_password(user_id: int, new_password: str) -> None:
    """Cập nhật mật khẩu mới (đã băm) cho tài khoản trong bảng users."""
    password_hash = generate_password_hash(new_password)
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE users SET password_hash = %s WHERE id = %s",
                (password_hash, user_id),
            )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()