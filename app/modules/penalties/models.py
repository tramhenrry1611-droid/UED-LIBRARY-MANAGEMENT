
"""Lớp Model cho mô-đun Penalties (Penalty, Notification)."""

from app.db import get_db_connection


# =====================================================
# PHẦN 1: QUẢN LÝ PHIẾU PHẠT (PENALTIES)
# =====================================================

def get_all_penalties():
    """Lấy danh sách tất cả phiếu phạt."""
    conn = get_db_connection()

    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT *
                FROM penalties
                ORDER BY created_at DESC
            """)
            return cur.fetchall()
    finally:
        conn.close()


def get_penalty_by_id(penalty_id):
    """Lấy thông tin một phiếu phạt theo ID."""
    conn = get_db_connection()

    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT *
                FROM penalties
                WHERE id = %s
            """, (penalty_id,))

            return cur.fetchone()
    finally:
        conn.close()


def get_penalties_by_reader(reader_id):
    """Lấy danh sách phiếu phạt của một độc giả."""
    conn = get_db_connection()

    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT *
                FROM penalties
                WHERE reader_id = %s
                ORDER BY created_at DESC
            """, (reader_id,))

            return cur.fetchall()
    finally:
        conn.close()


def create_penalty(data):
    """Tạo phiếu phạt mới."""
    conn = get_db_connection()

    try:
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO penalties (
                    reader_id,
                    borrow_id,
                    copy_id,
                    penalty_type,
                    days_overdue,
                    amount,
                    description,
                    status
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """, (
                data['reader_id'],
                data.get('borrow_id'),
                data.get('copy_id'),
                data['penalty_type'],
                data.get('days_overdue', 0),
                data['amount'],
                data.get('description'),
                'unpaid'
            ))

            penalty_id = cur.lastrowid

        conn.commit()
        return penalty_id

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


def update_penalty_status(penalty_id, status):
    """Cập nhật trạng thái thanh toán phiếu phạt."""

    allowed_statuses = ('unpaid', 'paid', 'waived')

    if status not in allowed_statuses:
        raise ValueError("Trạng thái phiếu phạt không hợp lệ.")

    conn = get_db_connection()

    try:
        with conn.cursor() as cur:
            cur.execute("""
                UPDATE penalties
                SET status = %s,
                    paid_at = %s
                WHERE id = %s
            """, (
                status,
                'NOW()' if False else None,
                penalty_id
            ))

            # Gán thời gian thanh toán khi trạng thái là paid
            if status == 'paid':
                cur.execute("""
                    UPDATE penalties
                    SET paid_at = NOW()
                    WHERE id = %s
                """, (penalty_id,))
            else:
                cur.execute("""
                    UPDATE penalties
                    SET paid_at = NULL
                    WHERE id = %s
                """, (penalty_id,))

        conn.commit()
        return True

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


# =====================================================
# PHẦN 2: QUẢN LÝ THÔNG BÁO (NOTIFICATIONS)
# =====================================================

def get_all_notifications():
    """Lấy danh sách tất cả thông báo."""
    conn = get_db_connection()

    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT *
                FROM notifications
                ORDER BY created_at DESC
            """)

            return cur.fetchall()
    finally:
        conn.close()


def get_notifications_by_reader(reader_id):
    """Lấy danh sách thông báo của độc giả."""
    conn = get_db_connection()

    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT *
                FROM notifications
                WHERE reader_id = %s
                ORDER BY created_at DESC
            """, (reader_id,))

            return cur.fetchall()
    finally:
        conn.close()


def create_notification(data):
    """Tạo thông báo mới."""
    conn = get_db_connection()

    try:
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO notifications (
                    reader_id,
                    title,
                    message,
                    notification_type,
                    is_read
                )
                VALUES (%s, %s, %s, %s, 0)
            """, (
                data['reader_id'],
                data['title'],
                data['message'],
                data['notification_type']
            ))

            notification_id = cur.lastrowid

        conn.commit()
        return notification_id

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


def mark_notification_as_read(notification_id):
    """Đánh dấu thông báo đã đọc."""
    conn = get_db_connection()

    try:
        with conn.cursor() as cur:
            cur.execute("""
                UPDATE notifications
                SET is_read = 1
                WHERE id = %s
            """, (notification_id,))

        conn.commit()
        return True

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


def delete_notification(notification_id):
    """Xóa một thông báo."""
    conn = get_db_connection()

    try:
        with conn.cursor() as cur:
            cur.execute("""
                DELETE FROM notifications
                WHERE id = %s
            """, (notification_id,))

        conn.commit()
        return True

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()
