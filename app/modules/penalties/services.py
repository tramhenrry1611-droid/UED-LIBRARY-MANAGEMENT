
"""Xử lý nghiệp vụ cho mô-đun Penalties."""

from datetime import date

from app.modules.penalties import models


# Số tiền phạt mỗi ngày quá hạn (VNĐ)
FINE_PER_DAY = 5000


def calculate_fine(due_date, return_date=None):
    """Tính tiền phạt dựa trên số ngày trả sách quá hạn."""

    if isinstance(due_date, str):
        due_date = date.fromisoformat(due_date)

    if return_date is None:
        return_date = date.today()
    elif isinstance(return_date, str):
        return_date = date.fromisoformat(return_date)

    days_overdue = max((return_date - due_date).days, 0)
    amount = days_overdue * FINE_PER_DAY

    return {
        "days_overdue": days_overdue,
        "amount": amount
    }


def create_overdue_penalty(reader_id, borrow_id, due_date,
                           return_date=None, copy_id=None):
    """Tạo phiếu phạt khi độc giả trả sách quá hạn."""

    result = calculate_fine(due_date, return_date)

    if result["days_overdue"] <= 0:
        return None

    penalty_data = {
        "reader_id": reader_id,
        "borrow_id": borrow_id,
        "copy_id": copy_id,
        "penalty_type": "overdue",
        "days_overdue": result["days_overdue"],
        "amount": result["amount"],
        "description": (
            f"Trả sách quá hạn {result['days_overdue']} ngày."
        )
    }

    penalty_id = models.create_penalty(penalty_data)

    models.create_notification({
        "reader_id": reader_id,
        "title": "Thông báo tiền phạt",
        "message": (
            f"Bạn bị phạt {result['amount']:,} VNĐ "
            f"do trả sách quá hạn {result['days_overdue']} ngày."
        ),
        "notification_type": "penalty"
    })

    return penalty_id


def get_penalty_list():
    """Lấy danh sách phiếu phạt."""
    return models.get_all_penalties()


def get_reader_penalties(reader_id):
    """Lấy danh sách phiếu phạt của độc giả."""
    return models.get_penalties_by_reader(reader_id)


def pay_penalty(penalty_id):
    """Cập nhật trạng thái phiếu phạt thành đã thanh toán."""

    penalty = models.get_penalty_by_id(penalty_id)

    if not penalty:
        raise ValueError("Không tìm thấy phiếu phạt.")

    if penalty["status"] == "paid":
        raise ValueError("Phiếu phạt đã được thanh toán.")

    return models.update_penalty_status(penalty_id, "paid")


def waive_penalty(penalty_id):
    """Miễn khoản tiền phạt."""

    penalty = models.get_penalty_by_id(penalty_id)

    if not penalty:
        raise ValueError("Không tìm thấy phiếu phạt.")

    return models.update_penalty_status(penalty_id, "waived")


def get_reader_notifications(reader_id):
    """Lấy thông báo của độc giả."""
    return models.get_notifications_by_reader(reader_id)


def mark_notification_read(notification_id):
    """Đánh dấu thông báo đã đọc."""
    return models.mark_notification_as_read(notification_id)

