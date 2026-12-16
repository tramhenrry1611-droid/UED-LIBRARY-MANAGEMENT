"""Nghiệp vụ lưu thông: hạn mức, thời hạn, tiền phạt và hàng đợi giữ chỗ."""

from datetime import date, datetime, timedelta

from . import models


class ServiceError(Exception):
    """Lỗi nghiệp vụ có nội dung an toàn để thông báo cho người dùng."""


LOAN_LIMITS = {"student": 5, "lecturer": 10}
LOAN_PERIODS = {"student": 14, "lecturer": 30}
FINE_PER_DAY = 1000
MAX_RENEWALS = 1


def _as_date(value) -> date:
    """Chuẩn hóa ngày nhận từ MySQL hoặc biểu mẫu."""
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value))


def loan_limit(reader_type: str) -> int:
    """Trả hạn mức mượn theo loại bạn đọc."""
    if reader_type not in LOAN_LIMITS:
        raise ServiceError("Loại bạn đọc không được phép mượn sách.")
    return LOAN_LIMITS[reader_type]


def due_date_for(reader_type: str, borrowed_at: date | None = None) -> date:
    """Tính ngày hẹn trả theo loại bạn đọc."""
    if reader_type not in LOAN_PERIODS:
        raise ServiceError("Loại bạn đọc không được phép mượn sách.")
    return (borrowed_at or date.today()) + timedelta(days=LOAN_PERIODS[reader_type])


def calculate_fine(due_date: date, returned_at: date | None = None) -> int:
    """Tính tiền phạt theo số ngày quá hạn, không phạt khi trả đúng hạn."""
    overdue_days = max(0, (_as_date(returned_at or date.today()) - _as_date(due_date)).days)
    return overdue_days * FINE_PER_DAY


def check_eligibility(reader_id: int, copies_to_borrow: int = 0) -> dict:
    """Kiểm tra thẻ, ngày hết hạn và hạn mức mượn tức thời."""
    reader = models.get_reader(reader_id)
    if not reader:
        raise ServiceError("Không tìm thấy bạn đọc.")
    if reader["card_status"] != "active":
        raise ServiceError("Thẻ thư viện đang bị khóa.")
    if reader.get("is_active") is not None and not bool(reader["is_active"]):
        raise ServiceError("Tài khoản bạn đọc đã bị vô hiệu hóa.")
    expiry = reader.get("card_expiry_date")
    if expiry and _as_date(expiry) < date.today():
        raise ServiceError("Thẻ thư viện đã hết hạn.")
    kind = reader["reader_type"]
    limit = loan_limit(kind)
    active = models.active_loan_count(reader_id)
    remaining = max(0, limit - active)
    if copies_to_borrow < 0:
        raise ServiceError("Số lượng sách không hợp lệ.")
    return {
        "reader_id": reader_id,
        "reader_type": kind,
        "limit": limit,
        "active_count": active,
        "remaining": remaining,
        "allowed": copies_to_borrow <= remaining,
        "message": f"Đang mượn {active}/{limit} bản; còn hạn mức {remaining} bản.",
    }


def issue_loan(reader_id: int, barcodes: list[str], issued_by: int | None = None) -> int:
    """Kiểm tra nghiệp vụ và lập phiếu mượn cho danh sách mã vạch."""
    clean_barcodes = list(dict.fromkeys(code.strip() for code in barcodes if code.strip()))
    if not clean_barcodes:
        raise ServiceError("Vui lòng nhập ít nhất một mã vạch sách.")
    eligibility = check_eligibility(reader_id, len(clean_barcodes))
    if not eligibility["allowed"]:
        raise ServiceError(
            f"Vượt hạn mức mượn ({eligibility['active_count']}/{eligibility['limit']} bản đang mượn)."
        )
    try:
        return models.create_loan(
            reader_id, clean_barcodes, due_date_for(eligibility["reader_type"]), issued_by,
            loan_limit(eligibility["reader_type"]),
        )
    except ValueError as exc:
        raise ServiceError(str(exc)) from exc


def return_book(detail_id: int, returned_at: date | None = None) -> dict:
    """Tính phạt và ghi nhận trả sách."""
    when = returned_at or date.today()
    loan = models.get_detail(detail_id)
    if not loan:
        raise ServiceError("Không tìm thấy chi tiết mượn.")
    if loan["returned_at"] is not None:
        raise ServiceError("Bản sao này đã được trả trước đó.")
    fine = calculate_fine(loan["due_date"], when)
    try:
        result = models.return_item(detail_id, when, fine, _as_date(loan["due_date"]))
    except ValueError as exc:
        raise ServiceError(str(exc)) from exc
    if result is None:
        raise ServiceError("Không tìm thấy chi tiết mượn.")
    return result


def renew_book(detail_id: int) -> date:
    """Gia hạn đúng một lần nếu sách chưa trả và không có người đặt giữ chỗ."""
    loan = models.get_detail(detail_id)
    if not loan:
        raise ServiceError("Không tìm thấy chi tiết mượn.")
    if loan["returned_at"] is not None:
        raise ServiceError("Không thể gia hạn sách đã trả.")
    if loan["renewal_count"] >= MAX_RENEWALS:
        raise ServiceError("Sách này đã được gia hạn tối đa một lần.")
    if models.has_active_reservation(loan["title_id"]):
        raise ServiceError("Không thể gia hạn vì đầu sách đang có người đặt giữ chỗ.")
    new_due = _as_date(loan["due_date"]) + timedelta(days=LOAN_PERIODS[loan["reader_type"]])
    try:
        if not models.renew_item(detail_id, new_due):
            raise ServiceError("Không thể gia hạn; trạng thái sách có thể đã thay đổi.")
    except ValueError as exc:
        raise ServiceError(str(exc)) from exc
    return new_due


def reserve_title(reader_id: int, title_id: int) -> int:
    """Đăng ký giữ chỗ và chuyển lỗi dữ liệu thành lỗi nghiệp vụ."""
    reader = models.get_reader(reader_id)
    if not reader:
        raise ServiceError("Không tìm thấy bạn đọc.")
    if reader["card_status"] != "active":
        raise ServiceError("Thẻ thư viện đang bị khóa.")
    if reader.get("is_active") is not None and not bool(reader["is_active"]):
        raise ServiceError("Tài khoản bạn đọc đã bị vô hiệu hóa.")
    expiry = reader.get("card_expiry_date")
    if expiry and _as_date(expiry) < date.today():
        raise ServiceError("Thẻ thư viện đã hết hạn.")
    try:
        return models.create_reservation(reader_id, title_id)
    except ValueError as exc:
        raise ServiceError(str(exc)) from exc


def cancel_hold(reservation_id: int, reader_id: int | None = None) -> None:
    """Hủy yêu cầu giữ chỗ của chính độc giả hoặc của thủ thư."""
    if not models.cancel_reservation(reservation_id, reader_id):
        raise ServiceError("Không thể hủy yêu cầu giữ chỗ này.")
