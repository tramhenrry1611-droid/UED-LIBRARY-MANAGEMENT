"""Luật nghiệp vụ của mô-đun Penalties: tính phạt, quét quá hạn, tạo & gửi thông báo.

Luồng chính `run_scan()` (chạy hằng ngày bằng `flask scan-overdue` hoặc nút trên trang Phạt):
  1. Quét borrow_details chưa trả (returned_at IS NULL) mà quá hạn -> tạo/cập nhật dòng phạt (không tạo trùng).
  2. Đồng bộ phạt của sách đã trả trễ: lấy fine_amount mà Circulation đã ghi lúc trả sách.
  3. Nhắc các sách sắp đến hạn.
  4. Khóa thẻ bạn đọc quá hạn quá LOCK_AFTER_DAYS ngày.
  5. Gửi email cho mọi thông báo đang chờ (và thử lại thông báo gửi lỗi trong 7 ngày gần đây).
"""

from datetime import date, datetime, timedelta

from flask import current_app

from . import emailer, models


EMAIL_RETRY_DAYS = 7   # chỉ gửi/thử lại thông báo tạo trong vòng 7 ngày gần đây


class ServiceError(Exception):
    """Lỗi nghiệp vụ, thông điệp tiếng Việt hiển thị trực tiếp cho người dùng."""


def _vnd(amount) -> str:
    return f"{int(amount):,}".replace(",", ".") + " đ"


def _d(value) -> date:
    return value.date() if isinstance(value, datetime) else value


# ----------------------------- Tính phạt -----------------------------
def calc_overdue_fine(days_overdue: int) -> int:
    """Phạt trễ = số ngày x FINE_PER_DAY. Giữ FINE_PER_DAY bằng hằng số cùng tên của Circulation (1.000đ)."""
    return max(0, days_overdue) * current_app.config["FINE_PER_DAY"]


def unpaid_fines_total(cur, reader_id) -> int:
    """Tổng tiền phạt chưa thu của bạn đọc (Circulation/Reports có thể dùng để chặn mượn / thống kê)."""
    return models.unpaid_total(cur, reader_id)


def pay_penalty(penalty_id: int) -> None:
    with models.db_cursor(commit=True) as cur:
        p = models.get_penalty(cur, penalty_id)
        if not p:
            raise ServiceError("Không tìm thấy phiếu phạt.")
        if p["status"] != "unpaid":
            raise ServiceError("Phiếu phạt này đã được xử lý.")
        if p["returned_at"] is None:
            raise ServiceError("Sách chưa được trả nên số tiền phạt còn tăng theo ngày. "
                               "Hãy ghi nhận trả sách trước khi thu phạt.")
        models.set_penalty_status(cur, penalty_id, "paid")


def waive_penalty(penalty_id: int) -> None:
    with models.db_cursor(commit=True) as cur:
        p = models.get_penalty(cur, penalty_id)
        if not p:
            raise ServiceError("Không tìm thấy phiếu phạt.")
        if p["status"] != "unpaid":
            raise ServiceError("Phiếu phạt này đã được xử lý.")
        models.set_penalty_status(cur, penalty_id, "waived")


# ----------------------------- Quét quá hạn -----------------------------
def scan_overdue(cur, today: date) -> dict:
    cfg = current_app.config
    stats = {"overdue_loans": 0, "new_penalties": 0, "overdue_notices": 0,
             "due_soon_notices": 0, "locked_cards": 0}
    worst: dict[int, int] = {}   # reader_id -> số ngày quá hạn lớn nhất

    # Sách đã trả trễ: Circulation đã tính fine_amount lúc trả -> ghi nhận thành phiếu phạt chính thức
    for loan in models.fetch_unsynced_returned_fines(cur):
        days = (_d(loan["returned_at"]) - _d(loan["due_date"])).days
        amount = int(loan["fine_amount"])
        if models.upsert_penalty(cur, loan["detail_id"], loan["reader_id"], "overdue", days, amount):
            stats["new_penalties"] += 1
        # Luôn báo số tiền phạt chốt khi trả sách (dedup_key chặn gửi trùng)
        models.insert_notification(
            cur, loan["reader_id"], "fine", f"Phiếu phạt: {loan['title']}",
            f"Bạn trả trễ {days} ngày cuốn \"{loan['title']}\", tiền phạt {_vnd(amount)}. "
            f"Vui lòng đến thư viện để nộp phạt.",
            f"fine:{loan['detail_id']}", loan["detail_id"],
        )

    for loan in models.fetch_overdue_loans(cur, today):
        stats["overdue_loans"] += 1
        days = (today - _d(loan["due_date"])).days
        amount = calc_overdue_fine(days)
        if models.upsert_penalty(cur, loan["detail_id"], loan["reader_id"], "overdue", days, amount):
            stats["new_penalties"] += 1
        worst[loan["reader_id"]] = max(worst.get(loan["reader_id"], 0), days)

        # Nhắc lần đầu khi quá hạn, sau đó mỗi 7 ngày một lần (bền vững kể cả khi quét sót ngày)
        bucket = (days - 1) // 7
        if models.insert_notification(
            cur, loan["reader_id"], "overdue",
            f"Sách quá hạn {days} ngày: {loan['title']}",
            f"Cuốn \"{loan['title']}\" (mã {loan['barcode']}) đã quá hạn {days} ngày "
            f"(hạn trả {_d(loan['due_date']):%d/%m/%Y}). Tiền phạt tạm tính: {_vnd(amount)} "
            f"({_vnd(cfg['FINE_PER_DAY'])}/ngày). Vui lòng trả sách sớm.",
            f"overdue:{loan['detail_id']}:{bucket}", loan["detail_id"],
        ):
            stats["overdue_notices"] += 1

    until = today + timedelta(days=cfg["DUE_SOON_DAYS"])
    for loan in models.fetch_due_soon_loans(cur, today, until):
        left = (_d(loan["due_date"]) - today).days
        when = "hôm nay" if left == 0 else f"sau {left} ngày"
        if models.insert_notification(
            cur, loan["reader_id"], "due_soon",
            f"Sắp đến hạn trả: {loan['title']}",
            f"Cuốn \"{loan['title']}\" (mã {loan['barcode']}) đến hạn trả {when} "
            f"({_d(loan['due_date']):%d/%m/%Y}). Hãy trả hoặc gia hạn để tránh bị phạt.",
            f"due_soon:{loan['detail_id']}:{_d(loan['due_date']).isoformat()}", loan["detail_id"],
        ):
            stats["due_soon_notices"] += 1

    for reader_id, days in worst.items():
        if days > cfg["LOCK_AFTER_DAYS"] and models.lock_card(cur, reader_id):
            stats["locked_cards"] += 1
            models.insert_notification(
                cur, reader_id, "card_locked", "Thẻ thư viện bị khóa",
                f"Thẻ của bạn đã bị khóa do có sách quá hạn hơn {cfg['LOCK_AFTER_DAYS']} ngày. "
                f"Hãy trả sách và nộp phạt để được mở khóa.",
                f"card_locked:{reader_id}:{today.isoformat()}",
            )
    return stats


# ----------------------------- Gửi email -----------------------------
def send_pending_emails(now: datetime | None = None) -> dict:
    """Gửi mọi thông báo chờ/lỗi. Mỗi thông báo ghi kết quả riêng, 1 mail lỗi không chặn mail khác."""
    now = now or datetime.now()
    cfg = current_app.config
    result = {"sent": 0, "failed": 0, "skipped": 0, "pending": 0}
    configured = emailer.is_configured(cfg)

    with models.db_cursor() as cur:
        rows = models.fetch_emails_to_send(cur, now - timedelta(days=EMAIL_RETRY_DAYS))

    for row in rows:
        if not configured:
            # Chưa có SMTP: giữ nguyên 'pending', sẽ tự gửi khi quản trị điền MAIL_* (trong 7 ngày)
            result["pending"] += 1
            continue
        if not row["email"]:
            status, error = "skipped", "Bạn đọc chưa có địa chỉ email."
        else:
            body = (f"Xin chào {row['full_name']},\n\n{row['message']}\n\n"
                    f"Trân trọng,\n{cfg['MAIL_SENDER_NAME']} - Trường ĐH Sư phạm - ĐH Đà Nẵng")
            try:
                emailer.send_email(cfg, row["email"], f"[Thư viện UED] {row['title']}", body)
                status, error = "sent", None
            except Exception as exc:   # smtplib.SMTPException, OSError, timeout...
                status, error = "failed", f"{type(exc).__name__}: {exc}"
        with models.db_cursor(commit=True) as cur:
            models.set_email_result(cur, row["id"], status, error)
        result[status] += 1
    return result


def run_scan(today: date | None = None, send_emails: bool = True) -> dict:
    """Quét quá hạn + tính phạt + tạo thông báo + gửi email. Idempotent: chạy lại nhiều lần vẫn an toàn."""
    today = today or date.today()
    with models.db_cursor(commit=True) as cur:
        stats = scan_overdue(cur, today)
    stats["email"] = send_pending_emails() if send_emails else None
    return stats
