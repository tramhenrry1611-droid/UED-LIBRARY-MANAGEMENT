"""Truy vấn SQL thuần cho mượn, trả, gia hạn và đặt giữ chỗ."""

from contextlib import contextmanager
from datetime import date

from app.db import get_db_connection


@contextmanager
def _cursor(commit: bool = False):
    """Mở cursor từ điển và bảo đảm commit/rollback/đóng kết nối."""
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            yield cur
        if commit:
            conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _like(value: str) -> str:
    """Escape ký tự đại diện trong cụm tìm kiếm LIKE."""
    return "%" + value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


def list_loans(keyword: str = "", status: str = "", reader_id: int | None = None) -> list[dict]:
    """Liệt kê phiếu mượn và lịch sử, có thể lọc theo độc giả, mã vạch và trạng thái."""
    sql = """
        SELECT bs.id, bs.reader_id, r.reader_code, r.full_name, bs.borrowed_at,
               COALESCE(MIN(CASE WHEN bd.returned_at IS NULL THEN bd.due_date END),
                        bs.due_date) AS due_date, bs.status,
               COUNT(bd.id) AS item_count,
               SUM(CASE WHEN bd.returned_at IS NULL THEN 1 ELSE 0 END) AS active_count
        FROM borrow_slips bs
        JOIN readers r ON r.id = bs.reader_id
        LEFT JOIN borrow_details bd ON bd.borrow_slip_id = bs.id
    """
    clauses: list[str] = []
    params: list[object] = []
    if keyword.strip():
        like = _like(keyword.strip())
        clauses.append(
            "(r.reader_code LIKE %s OR r.full_name LIKE %s OR EXISTS ("
            "SELECT 1 FROM borrow_details x JOIN book_copies c ON c.id=x.copy_id "
            "WHERE x.borrow_slip_id=bs.id AND c.barcode LIKE %s))"
        )
        params.extend([like, like, like])
    if status in ("active", "returned"):
        clauses.append("bs.status = %s")
        params.append(status)
    if reader_id is not None:
        clauses.append("bs.reader_id = %s")
        params.append(reader_id)
    if clauses:
        sql += " WHERE " + " AND ".join(clauses)
    sql += " GROUP BY bs.id, bs.reader_id, r.reader_code, r.full_name, bs.borrowed_at, bs.due_date, bs.status ORDER BY bs.id DESC"
    with _cursor() as cur:
        cur.execute(sql, tuple(params))
        return cur.fetchall()


def get_loan(slip_id: int) -> dict | None:
    """Lấy phiếu mượn cùng danh sách bản sao đã mượn."""
    with _cursor() as cur:
        cur.execute(
            """
            SELECT bs.*, r.reader_code, r.full_name, r.reader_type
            FROM borrow_slips bs JOIN readers r ON r.id=bs.reader_id
            WHERE bs.id=%s
            """,
            (slip_id,),
        )
        slip = cur.fetchone()
        if not slip:
            return None
        cur.execute(
            """
            SELECT bd.id AS detail_id, bd.copy_id, bd.due_date, bd.returned_at, bd.renewal_count,
                   bd.fine_amount, c.barcode, t.title
            FROM borrow_details bd
            JOIN book_copies c ON c.id=bd.copy_id
            JOIN book_titles t ON t.id=c.title_id
            WHERE bd.borrow_slip_id=%s ORDER BY bd.id
            """,
            (slip_id,),
        )
        slip["items"] = cur.fetchall()
        return slip


def get_detail(detail_id: int) -> dict | None:
    """Lấy trạng thái chi tiết mượn phục vụ trả và gia hạn."""
    with _cursor() as cur:
        cur.execute(
            """
            SELECT bd.id, bd.returned_at, bd.renewal_count, bs.reader_id, bs.id AS slip_id,
                   bd.due_date, r.reader_type, c.title_id
            FROM borrow_details bd
            JOIN borrow_slips bs ON bs.id=bd.borrow_slip_id
            JOIN readers r ON r.id=bs.reader_id
            JOIN book_copies c ON c.id=bd.copy_id
            WHERE bd.id=%s
            """,
            (detail_id,),
        )
        return cur.fetchone()


def has_active_reservation(title_id: int) -> bool:
    """Kiểm tra đầu sách có người trong hàng đợi giữ chỗ hay không."""
    with _cursor() as cur:
        cur.execute(
            "SELECT 1 FROM reservations WHERE title_id=%s AND status IN ('waiting','ready') LIMIT 1",
            (title_id,),
        )
        return cur.fetchone() is not None


def get_reader(reader_id: int) -> dict | None:
    """Tìm bạn đọc kèm tình trạng thẻ và tài khoản."""
    with _cursor() as cur:
        cur.execute(
            """
            SELECT r.id AS reader_id, r.user_id, r.reader_code, r.reader_type,
                   r.full_name, r.card_status, r.card_expiry_date, u.role, u.is_active
            FROM readers r LEFT JOIN users u ON u.id=r.user_id
            WHERE r.id=%s
            """,
            (reader_id,),
        )
        return cur.fetchone()


def reader_for_user(user_id: int) -> dict | None:
    """Lấy thẻ bạn đọc tương ứng với tài khoản đang đăng nhập."""
    with _cursor() as cur:
        cur.execute("SELECT id AS reader_id FROM readers WHERE user_id=%s", (user_id,))
        return cur.fetchone()


def search_readers(keyword: str, limit: int = 10) -> list[dict]:
    """Tìm nhanh bạn đọc theo mã, họ tên hoặc số thẻ."""
    like = _like(keyword.strip())
    with _cursor() as cur:
        cur.execute(
            """
            SELECT id AS reader_id, reader_code, full_name, reader_type, card_status
            FROM readers
            WHERE reader_code LIKE %s OR full_name LIKE %s OR card_number LIKE %s
            ORDER BY full_name LIMIT %s
            """,
            (like, like, like, limit),
        )
        return cur.fetchall()


def get_copy_by_barcode(barcode: str) -> dict | None:
    """Tra cứu nhanh một bản sao sách bằng mã vạch."""
    with _cursor() as cur:
        cur.execute(
            """
            SELECT c.id AS copy_id, c.barcode, c.status, c.title_id, t.title
            FROM book_copies c JOIN book_titles t ON t.id=c.title_id
            WHERE c.barcode=%s
            """,
            (barcode,),
        )
        return cur.fetchone()


def active_loan_count(reader_id: int) -> int:
    """Đếm số bản sao hiện đang do bạn đọc nắm giữ."""
    with _cursor() as cur:
        cur.execute(
            """
            SELECT COUNT(*) AS total FROM borrow_details bd
            JOIN borrow_slips bs ON bs.id=bd.borrow_slip_id
            WHERE bs.reader_id=%s AND bd.returned_at IS NULL
            """,
            (reader_id,),
        )
        return cur.fetchone()["total"]


def create_loan(
    reader_id: int, barcodes: list[str], due_date: date, issued_by: int | None, limit: int
) -> int:
    """Tạo phiếu và chi tiết mượn trong cùng giao dịch, khóa độc giả và các bản sao."""
    if not barcodes:
        raise ValueError("Vui lòng nhập ít nhất một mã vạch sách.")
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT r.id, r.card_status, r.card_expiry_date, u.is_active
                FROM readers r LEFT JOIN users u ON u.id=r.user_id
                WHERE r.id=%s FOR UPDATE
                """,
                (reader_id,),
            )
            reader = cur.fetchone()
            if not reader:
                raise ValueError("Không tìm thấy bạn đọc.")
            if reader["card_status"] != "active":
                raise ValueError("Thẻ thư viện đang bị khóa.")
            if reader["card_expiry_date"] and reader["card_expiry_date"] < date.today():
                raise ValueError("Thẻ thư viện đã hết hạn.")
            if reader["is_active"] is not None and not bool(reader["is_active"]):
                raise ValueError("Tài khoản bạn đọc đã bị vô hiệu hóa.")
            cur.execute(
                """
                SELECT c.id, c.barcode, c.status, c.title_id
                FROM book_copies c WHERE c.barcode IN ({})
                FOR UPDATE
                """.format(", ".join(["%s"] * len(barcodes))),
                tuple(barcodes),
            )
            copies = cur.fetchall()
            if len(copies) != len(barcodes):
                raise ValueError("Có mã sách không tồn tại.")

            cur.execute(
                """
                SELECT COUNT(*) AS total FROM borrow_details bd
                JOIN borrow_slips bs ON bs.id=bd.borrow_slip_id
                WHERE bs.reader_id=%s AND bd.returned_at IS NULL
                """,
                (reader_id,),
            )
            active_count = cur.fetchone()["total"]
            if active_count + len(barcodes) > limit:
                raise ValueError("Bạn đọc đã vượt hạn mức mượn.")

            for copy in copies:
                if copy["status"] == "reserved":
                    cur.execute(
                        """
                        SELECT id FROM reservations
                        WHERE reader_id=%s AND title_id=%s AND reserved_copy_id=%s
                          AND status='ready' FOR UPDATE
                        """,
                        (reader_id, copy["title_id"], copy["id"]),
                    )
                    if not cur.fetchone():
                        raise ValueError(f"Sách {copy['barcode']} đang được giữ cho bạn đọc khác.")
                elif copy["status"] != "available":
                    raise ValueError(f"Sách {copy['barcode']} hiện không sẵn sàng.")

            cur.execute(
                "INSERT INTO borrow_slips (reader_id, issued_by, borrowed_at, due_date, status) "
                "VALUES (%s, %s, CURRENT_DATE, %s, 'active')",
                (reader_id, issued_by, due_date),
            )
            slip_id = cur.lastrowid
            for copy in copies:
                cur.execute(
                    "INSERT INTO borrow_details (borrow_slip_id, copy_id, due_date) VALUES (%s, %s, %s)",
                    (slip_id, copy["id"], due_date),
                )
                cur.execute("UPDATE book_copies SET status='borrowed' WHERE id=%s", (copy["id"],))
                cur.execute(
                    """
                    UPDATE reservations SET status='fulfilled', reserved_copy_id=NULL
                    WHERE reader_id=%s AND title_id=%s AND reserved_copy_id=%s AND status='ready'
                    """,
                    (reader_id, copy["title_id"], copy["id"]),
                )
        conn.commit()
        return slip_id
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def return_item(
    detail_id: int, returned_at: date, fine_amount: int, expected_due_date: date
) -> dict | None:
    """Ghi nhận trả sách, tính phạt và phân bản sao cho người giữ chỗ kế tiếp trong một giao dịch."""
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT c.title_id FROM borrow_details bd
                JOIN book_copies c ON c.id=bd.copy_id WHERE bd.id=%s
                """,
                (detail_id,),
            )
            header = cur.fetchone()
            if not header:
                conn.rollback()
                return None
            cur.execute(
                "SELECT id FROM book_titles WHERE id=%s FOR UPDATE",
                (header["title_id"],),
            )
            cur.execute(
                """
                SELECT bd.id, bd.copy_id, bd.returned_at, bs.id AS slip_id,
                           bd.due_date, c.title_id
                FROM borrow_details bd
                JOIN borrow_slips bs ON bs.id=bd.borrow_slip_id
                JOIN book_copies c ON c.id=bd.copy_id
                WHERE bd.id=%s FOR UPDATE
                """,
                (detail_id,),
            )
            item = cur.fetchone()
            if not item:
                conn.rollback()
                return None
            if item["returned_at"] is not None:
                raise ValueError("Bản sao này đã được trả trước đó.")
            if item["due_date"] != expected_due_date:
                raise ValueError("Ngày hẹn trả đã thay đổi. Vui lòng tải lại phiếu và thử lại.")
            cur.execute(
                "UPDATE borrow_details SET returned_at=%s, fine_amount=%s WHERE id=%s",
                (returned_at, fine_amount, detail_id),
            )
            cur.execute(
                """
                SELECT id, reader_id FROM reservations
                WHERE title_id=%s AND status='waiting'
                ORDER BY created_at, id LIMIT 1 FOR UPDATE
                """,
                (item["title_id"],),
            )
            reservation = cur.fetchone()
            if reservation:
                cur.execute(
                    "UPDATE reservations SET status='ready', reserved_copy_id=%s WHERE id=%s",
                    (item["copy_id"], reservation["id"]),
                )
                copy_status = "reserved"
            else:
                copy_status = "available"
            cur.execute(
                "UPDATE book_copies SET status=%s WHERE id=%s",
                (copy_status, item["copy_id"]),
            )
            cur.execute(
                """
                UPDATE borrow_slips SET status='returned'
                WHERE id=%s AND NOT EXISTS (
                    SELECT 1 FROM borrow_details
                    WHERE borrow_slip_id=%s AND returned_at IS NULL
                )
                """,
                (item["slip_id"], item["slip_id"]),
            )
        conn.commit()
        return {"due_date": item["due_date"], "fine_amount": fine_amount, "reservation": reservation}
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def renew_item(detail_id: int, new_due_date: date) -> bool:
    """Gia hạn một chi tiết mượn, khóa giao dịch để tránh gia hạn trùng."""
    with _cursor(commit=True) as cur:
        cur.execute(
            """
            SELECT bd.id, bd.returned_at, bd.renewal_count, c.title_id
            FROM borrow_details bd JOIN book_copies c ON c.id=bd.copy_id
            WHERE bd.id=%s FOR UPDATE
            """,
            (detail_id,),
        )
        item = cur.fetchone()
        if not item or item["returned_at"] is not None or item["renewal_count"] >= 1:
            return False
        cur.execute("SELECT id FROM book_titles WHERE id=%s FOR UPDATE", (item["title_id"],))
        cur.execute(
            "SELECT id FROM reservations WHERE title_id=%s AND status IN ('waiting','ready') LIMIT 1",
            (item["title_id"],),
        )
        if cur.fetchone():
            return False
        cur.execute(
            "UPDATE borrow_details SET due_date=%s, renewal_count=renewal_count+1 WHERE id=%s",
            (new_due_date, detail_id),
        )
        return cur.rowcount > 0


def list_reservations(reader_id: int | None = None, status: str = "") -> list[dict]:
    """Liệt kê hàng đợi giữ chỗ của một độc giả hoặc toàn hệ thống."""
    sql = """
        SELECT rs.id, rs.reader_id, rs.title_id, rs.status, rs.created_at,
               rs.reserved_copy_id, r.reader_code, r.full_name, t.title,
               c.barcode AS reserved_barcode
        FROM reservations rs
        JOIN readers r ON r.id=rs.reader_id
        JOIN book_titles t ON t.id=rs.title_id
        LEFT JOIN book_copies c ON c.id=rs.reserved_copy_id
        WHERE 1=1
    """
    params: list[object] = []
    if reader_id is not None:
        sql += " AND rs.reader_id=%s"
        params.append(reader_id)
    if status in ("waiting", "ready", "fulfilled", "cancelled"):
        sql += " AND rs.status=%s"
        params.append(status)
    sql += " ORDER BY FIELD(rs.status, 'ready', 'waiting', 'fulfilled', 'cancelled'), rs.created_at"
    with _cursor() as cur:
        cur.execute(sql, tuple(params))
        return cur.fetchall()


def create_reservation(reader_id: int, title_id: int) -> int:
    """Thêm một yêu cầu giữ chỗ đang chờ vào cuối hàng đợi."""
    with _cursor(commit=True) as cur:
        cur.execute(
            """
            SELECT r.id, r.card_status, r.card_expiry_date, u.is_active
            FROM readers r LEFT JOIN users u ON u.id=r.user_id
            WHERE r.id=%s FOR UPDATE
            """,
            (reader_id,),
        )
        reader = cur.fetchone()
        if not reader:
            raise ValueError("Không tìm thấy bạn đọc.")
        if reader["card_status"] != "active":
            raise ValueError("Thẻ thư viện đang bị khóa.")
        if reader["card_expiry_date"] and reader["card_expiry_date"] < date.today():
            raise ValueError("Thẻ thư viện đã hết hạn.")
        if reader["is_active"] is not None and not bool(reader["is_active"]):
            raise ValueError("Tài khoản bạn đọc đã bị vô hiệu hóa.")
        cur.execute("SELECT id FROM book_titles WHERE id=%s FOR UPDATE", (title_id,))
        if not cur.fetchone():
            raise ValueError("Không tìm thấy đầu sách.")
        cur.execute(
            "SELECT id FROM reservations WHERE reader_id=%s AND title_id=%s "
            "AND status IN ('waiting','ready') LIMIT 1",
            (reader_id, title_id),
        )
        if cur.fetchone():
            raise ValueError("Bạn đã có yêu cầu giữ chỗ đang hoạt động cho đầu sách này.")
        cur.execute(
            "INSERT INTO reservations (reader_id, title_id, status) VALUES (%s, %s, 'waiting')",
            (reader_id, title_id),
        )
        reservation_id = cur.lastrowid
        _allocate_title_queue(cur, title_id)
        return reservation_id


def _allocate_title_queue(cur, title_id: int) -> None:
    """Cấp các bản sao sẵn có theo đúng thứ tự đăng ký trong cùng giao dịch."""
    while True:
        cur.execute(
            "SELECT id FROM reservations WHERE title_id=%s AND status='waiting' "
            "ORDER BY created_at, id LIMIT 1 FOR UPDATE",
            (title_id,),
        )
        hold = cur.fetchone()
        if not hold:
            return
        cur.execute(
            "SELECT id FROM book_copies WHERE title_id=%s AND status='available' "
            "ORDER BY id LIMIT 1 FOR UPDATE",
            (title_id,),
        )
        copy = cur.fetchone()
        if not copy:
            return
        cur.execute(
            "UPDATE reservations SET status='ready', reserved_copy_id=%s WHERE id=%s",
            (copy["id"], hold["id"]),
        )
        cur.execute("UPDATE book_copies SET status='reserved' WHERE id=%s", (copy["id"],))


def cancel_reservation(reservation_id: int, reader_id: int | None = None) -> bool:
    """Hủy yêu cầu đang chờ hoặc sẵn sàng, đồng thời chuyển bản giữ sang người kế tiếp."""
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            sql = "SELECT * FROM reservations WHERE id=%s FOR UPDATE"
            cur.execute(sql, (reservation_id,))
            reservation = cur.fetchone()
            if (not reservation or reservation["status"] not in ("waiting", "ready")
                    or (reader_id is not None and reservation["reader_id"] != reader_id)):
                conn.rollback()
                return False
            cur.execute(
                "SELECT id FROM book_titles WHERE id=%s FOR UPDATE",
                (reservation["title_id"],),
            )
            freed_copy = reservation["reserved_copy_id"]
            cur.execute(
                "UPDATE reservations SET status='cancelled', reserved_copy_id=NULL WHERE id=%s",
                (reservation_id,),
            )
            if freed_copy:
                cur.execute(
                    """
                    SELECT id FROM reservations WHERE title_id=%s AND status='waiting'
                    ORDER BY created_at, id LIMIT 1 FOR UPDATE
                    """,
                    (reservation["title_id"],),
                )
                next_hold = cur.fetchone()
                if next_hold:
                    cur.execute(
                        "UPDATE reservations SET status='ready', reserved_copy_id=%s WHERE id=%s",
                        (freed_copy, next_hold["id"]),
                    )
                else:
                    cur.execute(
                        "UPDATE book_copies SET status='available' WHERE id=%s",
                        (freed_copy,),
                    )
        conn.commit()
        return True
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
