"""Lớp Model cho mô-đun Books (TV2 - Hoài Linh).

Chứa toàn bộ câu lệnh SQL (PyMySQL) của mô-đun: BookTitle, BookCopy, Category, Author, Faculty.
Chỉ truy cập dữ liệu, KHÔNG chứa luật nghiệp vụ (luật nằm ở services.py).
Mọi câu lệnh dùng tham số %s để tránh SQL Injection.
"""
from contextlib import contextmanager

import pymysql.cursors

from app.db import get_db_connection


class CopyStatus:
    """Trạng thái bản sao. TV3 (mượn/trả) và TV4 (phạt) dùng chung các hằng này."""
    AVAILABLE = "available"      # Sẵn sàng cho mượn
    BORROWED = "borrowed"        # Đang được mượn (TV3 cập nhật)
    RESERVED = "reserved"        # Đang giữ chỗ cho bạn đọc (TV3 cập nhật)
    LOST = "lost"                # Mất (TV4 cập nhật khi tính phạt)
    DAMAGED = "damaged"          # Hư hỏng (TV4 cập nhật khi tính phạt)
    MAINTENANCE = "maintenance"  # Đang sửa chữa / kiểm kê

    LABELS = {
        AVAILABLE: "Sẵn sàng", BORROWED: "Đang mượn", RESERVED: "Đang giữ chỗ",
        LOST: "Mất", DAMAGED: "Hư hỏng", MAINTENANCE: "Bảo trì",
    }
    ALL = tuple(LABELS)
    MANUAL = (AVAILABLE, LOST, DAMAGED, MAINTENANCE)   # thủ thư được tự đặt
    LOCKED = (BORROWED, RESERVED)                      # chỉ phân hệ Mượn - Trả được đổi


# Bảng danh mục (tên bảng cố định, KHÔNG lấy từ người dùng)
CATALOG_TABLES = {"category": "categories", "author": "authors", "faculty": "faculties"}


@contextmanager
def db_cursor(commit=False):
    """Mở kết nối + cursor trả về dict; tự commit/rollback/đóng kết nối."""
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


def _like(text):
    """Thoát ký tự đặc biệt của LIKE rồi bọc %...%."""
    escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def _with_label(copy):
    if copy:
        copy["status_label"] = CopyStatus.LABELS.get(copy["status"], copy["status"])
    return copy


# ===================================================================
# Danh mục: categories / authors / faculties
# ===================================================================
def catalog_list(kind):
    table = CATALOG_TABLES[kind]
    with db_cursor() as cur:
        cur.execute(f"SELECT * FROM {table} ORDER BY name")
        return cur.fetchall()


def catalog_get(kind, item_id):
    table = CATALOG_TABLES[kind]
    with db_cursor() as cur:
        cur.execute(f"SELECT * FROM {table} WHERE id = %s", (item_id,))
        return cur.fetchone()


def catalog_name_exists(kind, name, exclude_id=0):
    table = CATALOG_TABLES[kind]
    with db_cursor() as cur:
        cur.execute(f"SELECT id FROM {table} WHERE name = %s AND id <> %s", (name, exclude_id))
        return cur.fetchone() is not None


def faculty_code_exists(code, exclude_id=0):
    with db_cursor() as cur:
        cur.execute("SELECT id FROM faculties WHERE code = %s AND id <> %s", (code, exclude_id))
        return cur.fetchone() is not None


def catalog_save(kind, item_id, name, code=None, description=None):
    table = CATALOG_TABLES[kind]

    with db_cursor(commit=True) as cur:
        if kind == "faculty":
            # Khoa chuyên ngành: chỉ lưu tên, không sử dụng mã khoa
            if item_id:
                cur.execute(
                    "UPDATE faculties SET name=%s WHERE id=%s",
                    (name, item_id)
                )
            else:
                cur.execute(
                    "INSERT INTO faculties (name) VALUES (%s)",
                    (name,)
                )

        elif kind == "category":
            if item_id:
                cur.execute(
                    "UPDATE categories SET name=%s, description=%s WHERE id=%s",
                    (name, description, item_id)
                )
            else:
                cur.execute(
                    "INSERT INTO categories (name, description) VALUES (%s, %s)",
                    (name, description)
                )

        else:
            if item_id:
                cur.execute(
                    f"UPDATE {table} SET name=%s WHERE id=%s",
                    (name, item_id)
                )
            else:
                cur.execute(
                    f"INSERT INTO {table} (name) VALUES (%s)",
                    (name,)
                )

        return item_id or cur.lastrowid


def catalog_in_use(kind, item_id):
    """True nếu còn đầu sách tham chiếu tới mục danh mục này."""
    with db_cursor() as cur:
        if kind == "author":
            cur.execute("SELECT 1 FROM book_authors WHERE author_id = %s LIMIT 1", (item_id,))
        else:
            column = "category_id" if kind == "category" else "faculty_id"
            cur.execute(f"SELECT 1 FROM book_titles WHERE {column} = %s LIMIT 1", (item_id,))
        return cur.fetchone() is not None


def catalog_delete(kind, item_id):
    table = CATALOG_TABLES[kind]
    with db_cursor(commit=True) as cur:
        cur.execute(f"DELETE FROM {table} WHERE id = %s", (item_id,))


# ===================================================================
# Đầu sách (book_titles)
# ===================================================================
_TITLE_SELECT = """
SELECT t.*, c.name AS category_name, f.name AS faculty_name,
  (SELECT GROUP_CONCAT(a.name ORDER BY a.name SEPARATOR ', ')
     FROM book_authors ba JOIN authors a ON a.id = ba.author_id
    WHERE ba.title_id = t.id) AS author_names,
  (SELECT COUNT(*) FROM book_copies bc WHERE bc.title_id = t.id) AS total_copies,
  (SELECT COUNT(*) FROM book_copies bc
    WHERE bc.title_id = t.id AND bc.status = 'available') AS available_copies
FROM book_titles t
LEFT JOIN categories c ON c.id = t.category_id
LEFT JOIN faculties  f ON f.id = t.faculty_id
"""


def title_search(q=None, category_id=None, faculty_id=None, author_id=None,
                 textbook_only=False, only_available=False, limit=12, offset=0):
    """Trả về (danh sách đầu sách, tổng số kết quả) cho trang tra cứu OPAC."""
    where, params = [], []
    if q:
        like = _like(q)
        where.append("""(t.title LIKE %s OR t.isbn LIKE %s OR t.publisher LIKE %s OR EXISTS (
            SELECT 1 FROM book_authors ba JOIN authors a ON a.id = ba.author_id
            WHERE ba.title_id = t.id AND a.name LIKE %s))""")
        params += [like, like, like, like]
    if category_id:
        where.append("t.category_id = %s"); params.append(category_id)
    if faculty_id:
        where.append("t.faculty_id = %s"); params.append(faculty_id)
    if author_id:
        where.append("EXISTS (SELECT 1 FROM book_authors ba WHERE ba.title_id = t.id AND ba.author_id = %s)")
        params.append(author_id)
    if textbook_only:
        where.append("t.is_textbook = 1")
    if only_available:
        where.append("EXISTS (SELECT 1 FROM book_copies bc WHERE bc.title_id = t.id AND bc.status = 'available')")
    clause = (" WHERE " + " AND ".join(where)) if where else ""
    with db_cursor() as cur:
        cur.execute("SELECT COUNT(*) AS n FROM book_titles t" + clause, params)
        total = cur.fetchone()["n"]
        cur.execute(_TITLE_SELECT + clause + " ORDER BY t.title LIMIT %s OFFSET %s",
                    params + [limit, offset])
        return cur.fetchall(), total


def title_get(title_id):
    with db_cursor() as cur:
        cur.execute(_TITLE_SELECT + " WHERE t.id = %s", (title_id,))
        return cur.fetchone()


def title_isbn_exists(isbn, exclude_id=0):
    with db_cursor() as cur:
        cur.execute("SELECT id, title FROM book_titles WHERE isbn = %s AND id <> %s", (isbn, exclude_id))
        return cur.fetchone()


def _set_authors(cur, title_id, author_names):
    cur.execute("DELETE FROM book_authors WHERE title_id = %s", (title_id,))
    for name in author_names:
        cur.execute("SELECT id FROM authors WHERE name = %s", (name,))
        row = cur.fetchone()
        author_id = row["id"] if row else None
        if not author_id:
            cur.execute("INSERT INTO authors (name) VALUES (%s)", (name,))
            author_id = cur.lastrowid
        cur.execute("INSERT IGNORE INTO book_authors (title_id, author_id) VALUES (%s, %s)",
                    (title_id, author_id))


_TITLE_COLUMNS = ("isbn", "title", "publisher", "publish_year", "edition", "pages",
                  "language", "description", "is_textbook", "category_id", "faculty_id")


def title_insert(fields, author_names):
    with db_cursor(commit=True) as cur:
        cur.execute(
            f"INSERT INTO book_titles ({', '.join(_TITLE_COLUMNS)}) "
            f"VALUES ({', '.join(['%s'] * len(_TITLE_COLUMNS))})",
            [fields[c] for c in _TITLE_COLUMNS])
        title_id = cur.lastrowid
        _set_authors(cur, title_id, author_names)
        return title_id


def title_update(title_id, fields, author_names):
    with db_cursor(commit=True) as cur:
        cur.execute(
            "UPDATE book_titles SET " + ", ".join(f"{c} = %s" for c in _TITLE_COLUMNS) + " WHERE id = %s",
            [fields[c] for c in _TITLE_COLUMNS] + [title_id])
        _set_authors(cur, title_id, author_names)


def title_delete(title_id):
    """Xóa đầu sách; bản sao và liên kết tác giả xóa theo (ON DELETE CASCADE)."""
    with db_cursor(commit=True) as cur:
        cur.execute("DELETE FROM book_titles WHERE id = %s", (title_id,))


# ===================================================================
# Bản sao (book_copies)
# ===================================================================
def copy_list(title_id):
    with db_cursor() as cur:
        cur.execute("SELECT * FROM book_copies WHERE title_id = %s ORDER BY barcode", (title_id,))
        return [_with_label(c) for c in cur.fetchall()]


def copy_get(copy_id):
    with db_cursor() as cur:
        cur.execute("""SELECT bc.*, t.title FROM book_copies bc
                       JOIN book_titles t ON t.id = bc.title_id WHERE bc.id = %s""", (copy_id,))
        return _with_label(cur.fetchone())


def copy_get_by_barcode(barcode):
    with db_cursor() as cur:
        cur.execute("""SELECT bc.*, t.title FROM book_copies bc
                       JOIN book_titles t ON t.id = bc.title_id WHERE bc.barcode = %s""", (barcode,))
        return _with_label(cur.fetchone())


def copy_insert_many(title_id, quantity, location, price, acquired_date, note):
    """Thêm `quantity` bản sao trong 1 giao dịch, mã vạch tăng dần: UED + 5 số đầu sách + 3 số thứ tự."""
    prefix = f"UED{title_id:05d}"
    with db_cursor(commit=True) as cur:
        cur.execute("SELECT MAX(barcode) AS last FROM book_copies WHERE barcode LIKE %s", (prefix + "%",))
        last = cur.fetchone()["last"]
        seq = int(last[len(prefix):]) if last else 0
        barcodes = []
        for _ in range(quantity):
            seq += 1
            code = f"{prefix}{seq:03d}"
            cur.execute("""INSERT INTO book_copies (title_id, barcode, status, location, price, acquired_date, note)
                           VALUES (%s, %s, 'available', %s, %s, %s, %s)""",
                        (title_id, code, location, price, acquired_date, note))
            barcodes.append(code)
        return barcodes


def copy_update(copy_id, location, price, note):
    with db_cursor(commit=True) as cur:
        cur.execute("UPDATE book_copies SET location=%s, price=%s, note=%s WHERE id=%s",
                    (location, price, note, copy_id))


def copy_set_status(copy_id, status):
    with db_cursor(commit=True) as cur:
        cur.execute("UPDATE book_copies SET status = %s WHERE id = %s", (status, copy_id))


def copy_delete(copy_id):
    with db_cursor(commit=True) as cur:
        cur.execute("DELETE FROM book_copies WHERE id = %s", (copy_id,))


def copy_count_available(title_id):
    with db_cursor() as cur:
        cur.execute("SELECT COUNT(*) AS n FROM book_copies WHERE title_id=%s AND status='available'", (title_id,))
        return cur.fetchone()["n"]


def copies_locked_of_title(title_id):
    """Mã vạch các bản sao đang mượn / giữ chỗ của một đầu sách."""
    marks = ", ".join(["%s"] * len(CopyStatus.LOCKED))
    with db_cursor() as cur:
        cur.execute(f"SELECT barcode FROM book_copies WHERE title_id = %s AND status IN ({marks})",
                    (title_id, *CopyStatus.LOCKED))
        return [r["barcode"] for r in cur.fetchall()]


def summary():
    """Số liệu tổng hợp cho dashboard (TV5)."""
    with db_cursor() as cur:
        cur.execute("SELECT COUNT(*) AS n FROM book_titles"); titles = cur.fetchone()["n"]
        cur.execute("SELECT status, COUNT(*) AS n FROM book_copies GROUP BY status")
        by_status = {r["status"]: r["n"] for r in cur.fetchall()}
        cur.execute("""SELECT f.name AS faculty, COUNT(bc.id) AS copies
                       FROM faculties f
                       JOIN book_titles t ON t.faculty_id = f.id
                       JOIN book_copies bc ON bc.title_id = t.id
                       GROUP BY f.id, f.name ORDER BY f.name""")
        by_faculty = cur.fetchall()
    return {"total_titles": titles, "total_copies": sum(by_status.values()),
            "by_status": {s: by_status.get(s, 0) for s in CopyStatus.ALL},
            "copies_by_faculty": by_faculty}
