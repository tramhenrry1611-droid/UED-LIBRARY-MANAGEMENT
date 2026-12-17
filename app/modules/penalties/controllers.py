
"""Lớp Controller cho mô-đun Penalties."""

from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    flash
)

from app.modules.penalties import services

penalties_bp = Blueprint("penalties", __name__)


@penalties_bp.route("/")
def index():
    """Trang chính mô-đun Vi phạm và Phạt quá hạn."""

    penalties = services.get_penalty_list()

    return render_template(
        "penalties/index.html",
        penalties=penalties
    )


@penalties_bp.route("/reader/<int:reader_id>")
def reader_penalties(reader_id):
    """Hiển thị danh sách phiếu phạt của độc giả."""

    penalties = services.get_reader_penalties(reader_id)

    return render_template(
        "penalties/index.html",
        penalties=penalties
    )


@penalties_bp.route("/pay/<int:penalty_id>", methods=["POST"])
def pay(penalty_id):
    """Thanh toán phiếu phạt."""

    try:
        services.pay_penalty(penalty_id)
        flash("Thanh toán tiền phạt thành công!", "success")

    except ValueError as e:
        flash(str(e), "warning")

    except Exception:
        flash("Có lỗi xảy ra khi thanh toán.", "danger")

    return redirect(url_for("penalties.index"))


@penalties_bp.route("/waive/<int:penalty_id>", methods=["POST"])
def waive(penalty_id):
    """Miễn tiền phạt."""

    try:
        services.waive_penalty(penalty_id)
        flash("Đã miễn khoản tiền phạt!", "success")

    except ValueError as e:
        flash(str(e), "warning")

    except Exception:
        flash("Có lỗi xảy ra khi miễn tiền phạt.", "danger")

    return redirect(url_for("penalties.index"))


@penalties_bp.route("/notifications/<int:reader_id>")
def notifications(reader_id):
    """Hiển thị thông báo của độc giả."""

    notifications = services.get_reader_notifications(reader_id)

    return render_template(
        "penalties/notifications.html",
        notifications=notifications
    )


@penalties_bp.route(
    "/notifications/read/<int:notification_id>",
    methods=["POST"]
)
def mark_read(notification_id):
    """Đánh dấu thông báo đã đọc."""

    try:
        services.mark_notification_read(notification_id)
        flash("Đã đánh dấu thông báo đã đọc!", "success")

    except Exception:
        flash("Không thể cập nhật thông báo.", "danger")

    reader_id = request.args.get("reader_id")

    if reader_id:
        return redirect(
            url_for("penalties.notifications", reader_id=reader_id)
        )

    return redirect(url_for("penalties.index"))
