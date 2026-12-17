"""Lớp Model cho mô-đun Penalties (penalties, notifications).

Chỉ chứa SQL. Các truy vấn quét quá hạn đọc trực tiếp bảng borrow_slips / borrow_details (phiếu mượn của
mô-đun Circulation) nên không import code của mô-đun khác, chỉ phụ thuộc cấu trúc bảng.
Hàm nhận `cur` được dùng trong cùng 1 giao dịch do services.py điều khiển.
"""

from contextlib import contextmanager

import pymysql.cursors

from app.db import get_db_connection


@contextmanager
def db_cursor(commit=False):
    conn = get_db_connection()
    try:
        with conn.cursor(pymysql.cursors.DictCursor) as cur:
            yield cur
        if commit:
            conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


# ----------------------------- Truy vấn phiếu mượn -----------------------------
_LOAN_FROM = """
    FROM borrow_details bd
    JOIN borrow_slips bs ON bs.id = bd.borrow_slip_id
    JOIN readers r ON r.id = bs.reader_id
    JOIN book_copies c ON c.id = bd.copy_id
    JOIN book_titles t ON t.id = c.title_id
"""
_LOAN_COLS = """
    SELECT bd.id AS detail_id, bd.due_date, bd.returned_at, bd.fine_amount,
           r.id AS reader_id, r.full_name, r.email, r.card_status,
           c.price, c.barcode, t.title
"""


def fetch_overdue_loans(cur, today):
    """Sách đang mượn (chưa trả) và đã quá hạn tại ngày `today`."""
    cur.execute(_LOAN_COLS + _LOAN_FROM + " WHERE bd.returned_at IS NULL AND bd.due_date < %s", (today,))
    return cur.fetchall()


def fetch_due_soon_loans(cur, today, until):
    """Sách đang mượn, hạn trả nằm trong khoảng [today, until]."""
    cur.execute(
        _LOAN_COLS + _LOAN_FROM + " WHERE bd.returned_at IS NULL AND bd.due_date BETWEEN %s AND %s",
        (today, until),
    )
    return cur.fetchall()


def fetch_unsynced_returned_fines(cur):
    """Sách đã trả trễ (Circulation đã ghi fine_amount) mà chưa có/chưa khớp dòng phạt tương ứng."""
    cur.execute(
        _LOAN_COLS + _LOAN_FROM + """
        LEFT JOIN penalties p ON p.borrow_detail_id = bd.id AND p.type = 'overdue'
        WHERE bd.returned_at IS NOT NULL AND bd.fine_amount > 0
          AND (p.id IS NULL OR (p.status = 'unpaid' AND p.amount <> bd.fine_amount))
        """
    )
    return cur.fetchall()


# ----------------------------- Phạt -----------------------------
def upsert_penalty(cur, detail_id, reader_id, ptype, days, amount, note=None):
    """Tạo mới hoặc cập nhật số ngày/tiền (chỉ khi còn 'unpaid'); trả về True nếu là bản ghi mới."""
    cur.execute(
        """
        INSERT INTO penalties (borrow_detail_id, reader_id, type, days_overdue, amount, note)
        VALUES (%s, %s, %s, %s, %s, %s)
        ON DUPLICATE KEY UPDATE
            days_overdue = IF(status = 'unpaid', VALUES(days_overdue), days_overdue),
            amount       = IF(status = 'unpaid', VALUES(amount), amount),
            note         = IF(status = 'unpaid', COALESCE(VALUES(note), note), note)
        """,
        (detail_id, reader_id, ptype, days, amount, note),
    )
    return cur.rowcount == 1   # 1 = INSERT, 2 = UPDATE, 0 = không đổi


def get_penalty(cur, penalty_id):
    cur.execute(
        """
        SELECT p.*, bd.returned_at
        FROM penalties p JOIN borrow_details bd ON bd.id = p.borrow_detail_id
        WHERE p.id = %s FOR UPDATE
        """,
        (penalty_id,),
    )
    return cur.fetchone()


def set_penalty_status(cur, penalty_id, status):
    cur.execute(
        "UPDATE penalties SET status = %s, paid_at = IF(%s = 'paid', NOW(), NULL) WHERE id = %s",
        (status, status, penalty_id),
    )


def unpaid_total(cur, reader_id):
    cur.execute(
        "SELECT COALESCE(SUM(amount), 0) AS total FROM penalties "
        "WHERE reader_id = %s AND status = 'unpaid'",
        (reader_id,),
    )
    return int(cur.fetchone()["total"])


def list_penalties(status=None):
    sql = """
        SELECT p.id, p.type, p.days_overdue, p.amount, p.status, p.note, p.created_at, p.paid_at,
               bd.returned_at, bd.due_date,
               r.reader_code, r.full_name, c.barcode, t.title
        FROM penalties p
        JOIN borrow_details bd ON bd.id = p.borrow_detail_id
        JOIN readers r ON r.id = p.reader_id
        JOIN book_copies c ON c.id = bd.copy_id
        JOIN book_titles t ON t.id = c.title_id
    """
    params = []
    if status:
        sql += " WHERE p.status = %s"
        params.append(status)
    sql += " ORDER BY p.id DESC LIMIT 200"
    with db_cursor() as cur:
        cur.execute(sql, tuple(params))
        return cur.fetchall()


def list_reader_penalties(reader_id):
    with db_cursor() as cur:
        cur.execute(
            "SELECT p.*, t.title FROM penalties p "
            "JOIN borrow_details bd ON bd.id = p.borrow_detail_id "
            "JOIN book_copies c ON c.id = bd.copy_id "
            "JOIN book_titles t ON t.id = c.title_id "
            "WHERE p.reader_id = %s ORDER BY p.id DESC",
            (reader_id,),
        )
        return cur.fetchall()


# ----------------------------- Thẻ -----------------------------
def lock_card(cur, reader_id):
    """Khóa thẻ đang hoạt động; trả về True nếu thực sự vừa khóa."""
    cur.execute(
        "UPDATE readers SET card_status = 'locked' WHERE id = %s AND card_status = 'active'",
        (reader_id,),
    )
    return cur.rowcount == 1


# ----------------------------- Thông báo -----------------------------
def insert_notification(cur, reader_id, ntype, title, message, dedup_key, borrow_detail_id=None):
    """Tạo thông báo; trả về id mới, hoặc None nếu dedup_key đã tồn tại (đã thông báo rồi)."""
    cur.execute(
        """
        INSERT IGNORE INTO notifications
            (reader_id, borrow_detail_id, type, title, message, dedup_key)
        VALUES (%s, %s, %s, %s, %s, %s)
        """,
        (reader_id, borrow_detail_id, ntype, title, message, dedup_key),
    )
    return cur.lastrowid if cur.rowcount == 1 else None


def fetch_emails_to_send(cur, retry_since):
    """Thông báo chờ gửi hoặc gửi lỗi, tạo từ `retry_since` trở lại đây (cũ hơn thì bỏ, tránh gửi tin lỗi thời)."""
    cur.execute(
        """
        SELECT n.id, n.title, n.message, r.email, r.full_name
        FROM notifications n JOIN readers r ON r.id = n.reader_id
        WHERE n.email_status IN ('pending', 'failed') AND n.created_at >= %s
        ORDER BY n.id
        """,
        (retry_since,),
    )
    return cur.fetchall()


def set_email_result(cur, notification_id, status, error=None):
    cur.execute(
        "UPDATE notifications SET email_status = %s, email_error = %s, "
        "email_sent_at = IF(%s = 'sent', NOW(), NULL) WHERE id = %s",
        (status, (error or "")[:255] or None, status, notification_id),
    )


def list_notifications(reader_id=None):
    sql = """
        SELECT n.id, n.type, n.title, n.message, n.is_read, n.email_status, n.email_error,
               n.email_sent_at, n.created_at, r.reader_code, r.full_name, r.email
        FROM notifications n JOIN readers r ON r.id = n.reader_id
    """
    params = []
    if reader_id is not None:
        sql += " WHERE n.reader_id = %s"
        params.append(reader_id)
    sql += " ORDER BY n.id DESC LIMIT 200"
    with db_cursor() as cur:
        cur.execute(sql, tuple(params))
        return cur.fetchall()


def mark_read(reader_id, notification_id):
    with db_cursor(commit=True) as cur:
        cur.execute(
            "UPDATE notifications SET is_read = 1 WHERE id = %s AND reader_id = %s",
            (notification_id, reader_id),
        )


def get_reader_id_by_user(user_id):
    with db_cursor() as cur:
        cur.execute("SELECT id FROM readers WHERE user_id = %s", (user_id,))
        row = cur.fetchone()
        return row["id"] if row else None


def summary():
    with db_cursor() as cur:
        cur.execute(
            "SELECT COALESCE(SUM(status='unpaid'),0) AS unpaid_count, "
            "COALESCE(SUM(IF(status='unpaid',amount,0)),0) AS unpaid_amount FROM penalties"
        )
        out = cur.fetchone()
        cur.execute(
            "SELECT COUNT(*) AS overdue FROM borrow_details "
            "WHERE returned_at IS NULL AND due_date < CURDATE()"
        )
        out["overdue_loans"] = cur.fetchone()["overdue"]
        cur.execute(
            "SELECT COALESCE(SUM(email_status IN ('pending','failed')),0) AS email_waiting "
            "FROM notifications WHERE created_at >= NOW() - INTERVAL 7 DAY"
        )
        out["email_waiting"] = cur.fetchone()["email_waiting"]
        return out
