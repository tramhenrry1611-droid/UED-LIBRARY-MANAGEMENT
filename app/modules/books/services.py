"""Lớp Service (luật nghiệp vụ) của mô-đun Books (TV2 - Hoài Linh).

Controllers chỉ gọi hàm trong file này. TV3/TV4/TV5 cũng import các hàm ở mục
"API cho thành viên khác" thay vì tự viết SQL lên bảng của TV2.
"""
import math
import re
from datetime import date, datetime

from . import models
from .models import CopyStatus


class ServiceError(Exception):
    """Lỗi nghiệp vụ, thông điệp tiếng Việt hiển thị trực tiếp cho người dùng."""


class Page:
    """Kết quả phân trang cho template."""

    def __init__(self, items, total, page, per_page):
        self.items, self.total, self.page, self.per_page = items, total, page, per_page
        self.pages = max(1, math.ceil(total / per_page))


# --------------------------------------------------------------------------
# Kiểm tra dữ liệu
# --------------------------------------------------------------------------
def normalize_isbn(raw):
    isbn = re.sub(r"[\s-]", "", (raw or "")).upper()
    if not isbn:
        return None
    if not re.fullmatch(r"\d{9}[\dX]|\d{13}", isbn):
        raise ServiceError("ISBN phải gồm 10 hoặc 13 ký tự (được dùng dấu gạch ngang).")
    return isbn


def _to_int(value, field, minimum=None, maximum=None, required=False):
    if value in (None, ""):
        if required:
            raise ServiceError(f"{field} không được để trống.")
        return None
    try:
        number = int(value)
    except (TypeError, ValueError):
        raise ServiceError(f"{field} phải là số nguyên.")
    if (minimum is not None and number < minimum) or (maximum is not None and number > maximum):
        raise ServiceError(f"{field} phải nằm trong khoảng {minimum} - {maximum}.")
    return number


def split_names(text):
    """'A; B, C' -> ['A', 'B', 'C'] (bỏ trùng không phân biệt hoa thường, giữ thứ tự)."""
    seen, result = set(), []
    for name in re.split(r"[;,\n]", text or ""):
        name = " ".join(name.split())
        if name and name.lower() not in seen:
            seen.add(name.lower())
            result.append(name)
    return result


def _clean_title_data(data, current_id=0):
    title = " ".join((data.get("title") or "").split())
    if not title:
        raise ServiceError("Nhan đề sách không được để trống.")
    isbn = normalize_isbn(data.get("isbn"))
    if isbn:
        dup = models.title_isbn_exists(isbn, current_id)
        if dup:
            raise ServiceError(f"ISBN {isbn} đã tồn tại (đầu sách: {dup['title']}).")
    category_id = _to_int(data.get("category_id"), "Thể loại")
    faculty_id = _to_int(data.get("faculty_id"), "Khoa")
    if category_id and not models.catalog_get("category", category_id):
        raise ServiceError("Thể loại không tồn tại.")
    if faculty_id and not models.catalog_get("faculty", faculty_id):
        raise ServiceError("Khoa không tồn tại.")
    return {
        "title": title, "isbn": isbn,
        "publish_year": _to_int(data.get("publish_year"), "Năm xuất bản", 1000, date.today().year + 1),
        "pages": _to_int(data.get("pages"), "Số trang", 1, 20000),
        "publisher": (data.get("publisher") or "").strip() or None,
        "edition": (data.get("edition") or "").strip() or None,
        "language": (data.get("language") or "").strip() or "Tiếng Việt",
        "description": (data.get("description") or "").strip() or None,
        "is_textbook": 1 if str(data.get("is_textbook", "")).lower() in ("1", "true", "on", "yes") else 0,
        "category_id": category_id, "faculty_id": faculty_id,
    }


# --------------------------------------------------------------------------
# Đầu sách: tra cứu OPAC + CRUD
# --------------------------------------------------------------------------
def search_titles(q=None, category_id=None, faculty_id=None, author_id=None,
                  textbook_only=False, only_available=False, page=1, per_page=12):
    page = max(page or 1, 1)
    items, total = models.title_search(
        (q or "").strip(), category_id, faculty_id, author_id, textbook_only, only_available,
        limit=per_page, offset=(page - 1) * per_page)
    return Page(items, total, page, per_page)


def get_title(title_id):
    """Trả về đầu sách kèm danh sách bản sao (key 'copies')."""
    title = models.title_get(title_id)
    if not title:
        raise ServiceError("Không tìm thấy đầu sách.")
    title["copies"] = models.copy_list(title_id)
    return title


def create_title(data, author_text=""):
    fields = _clean_title_data(data)
    return models.title_insert(fields, split_names(author_text))


def update_title(title_id, data, author_text=""):
    get_title(title_id)  # báo lỗi nếu không tồn tại
    fields = _clean_title_data(data, current_id=title_id)
    models.title_update(title_id, fields, split_names(author_text))


def delete_title(title_id):
    get_title(title_id)
    busy = models.copies_locked_of_title(title_id)
    if busy:
        raise ServiceError("Không thể xóa: còn bản sao đang mượn/giữ chỗ (" + ", ".join(busy) + ").")
    models.title_delete(title_id)


# --------------------------------------------------------------------------
# Bản sao (mã cá biệt / mã vạch)
# --------------------------------------------------------------------------
def add_copies(title_id, quantity=1, location=None, price=0, acquired_date=None, note=None):
    get_title(title_id)
    quantity = _to_int(quantity, "Số lượng", 1, 100, required=True)
    price = _to_int(price or 0, "Giá bìa", 0, 100_000_000)
    if isinstance(acquired_date, str):
        acquired_date = acquired_date.strip()
        if acquired_date:
            try:
                acquired_date = datetime.strptime(acquired_date, "%Y-%m-%d").date()
            except ValueError:
                raise ServiceError("Ngày nhập kho không hợp lệ (định dạng YYYY-MM-DD).")
    return models.copy_insert_many(
        title_id, quantity, (location or "").strip() or None, price,
        acquired_date or date.today(), (note or "").strip() or None)


def get_copy(copy_id):
    copy = models.copy_get(copy_id)
    if not copy:
        raise ServiceError("Không tìm thấy bản sao.")
    return copy


def update_copy(copy_id, location=None, price=None, note=None):
    copy = get_copy(copy_id)
    new_price = _to_int(price, "Giá bìa", 0, 100_000_000)
    models.copy_update(copy_id, (location or "").strip() or None,
                       copy["price"] if new_price is None else new_price,
                       (note or "").strip() or None)


def change_copy_status_manual(copy_id, new_status):
    """Thủ thư đổi trạng thái thủ công; không đụng vào bản sao đang mượn/giữ chỗ."""
    copy = get_copy(copy_id)
    if new_status not in CopyStatus.MANUAL:
        raise ServiceError("Trạng thái này do phân hệ Mượn - Trả quản lý, không đặt thủ công được.")
    if copy["status"] in CopyStatus.LOCKED:
        raise ServiceError(f"Bản sao {copy['barcode']} đang {copy['status_label'].lower()}, "
                           "hãy xử lý ở phân hệ Mượn - Trả trước.")
    models.copy_set_status(copy_id, new_status)


def delete_copy(copy_id):
    copy = get_copy(copy_id)
    if copy["status"] in CopyStatus.LOCKED:
        raise ServiceError(f"Không thể xóa bản sao {copy['barcode']} khi đang {copy['status_label'].lower()}.")
    models.copy_delete(copy_id)


# --------------------------------------------------------------------------
# Danh mục: thể loại, tác giả, khoa
# --------------------------------------------------------------------------
_IN_USE_MSG = {"category": "đang có sách thuộc thể loại này",
               "author": "tác giả này đang gắn với đầu sách",
               "faculty": "đang có sách thuộc khoa này"}


def list_catalog(kind):
    return models.catalog_list(kind)


def save_catalog_item(kind, name, item_id=None, code=None, description=None):
    name = " ".join((name or "").split())
    if not name:
        raise ServiceError("Tên không được để trống.")
    if item_id and not models.catalog_get(kind, item_id):
        raise ServiceError("Không tìm thấy mục cần sửa.")
    if models.catalog_name_exists(kind, name, item_id or 0):
        raise ServiceError(f"'{name}' đã tồn tại.")
    if kind == "faculty":
        code = (code or "").strip().upper()
        if not code:
            raise ServiceError("Mã khoa không được để trống.")
        if models.faculty_code_exists(code, item_id or 0):
            raise ServiceError(f"Mã khoa {code} đã tồn tại.")
    description = (description or "").strip() or None
    return models.catalog_save(kind, item_id, name, code, description)


def delete_catalog_item(kind, item_id):
    if not models.catalog_get(kind, item_id):
        raise ServiceError("Không tìm thấy mục cần xóa.")
    if models.catalog_in_use(kind, item_id):
        raise ServiceError(f"Không thể xóa: {_IN_USE_MSG[kind]}.")
    models.catalog_delete(kind, item_id)


# --------------------------------------------------------------------------
# API cho thành viên khác (TV3, TV4, TV5)
# --------------------------------------------------------------------------
def get_copy_by_barcode(barcode):
    """TV3 quét mã vạch khi lập phiếu mượn / trả. Trả về dict hoặc None."""
    return models.copy_get_by_barcode((barcode or "").strip())


def count_available(title_id):
    """TV3 dùng khi đặt giữ chỗ: còn bao nhiêu bản sẵn sàng."""
    return models.copy_count_available(title_id)


def set_copy_status(copy_id, status):
    """TV3 (borrowed/reserved/available) và TV4 (lost/damaged) gọi để đồng bộ trạng thái."""
    if status not in CopyStatus.ALL:
        raise ServiceError("Trạng thái bản sao không hợp lệ.")
    get_copy(copy_id)
    models.copy_set_status(copy_id, status)


def catalog_summary():
    """TV5 dùng cho dashboard: số đầu sách, số bản theo trạng thái, theo khoa."""
    return models.summary()
