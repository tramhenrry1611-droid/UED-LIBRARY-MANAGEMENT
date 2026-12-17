"""Lớp Controller cho mô-đun Penalties."""

from flask import Blueprint, flash, redirect, render_template, request, session, url_for

from app.modules.auth.decorators import login_required, role_required

from . import models, services
from .services import ServiceError

penalties_bp = Blueprint("penalties", __name__)

STAFF = ("admin", "librarian")


@penalties_bp.route("/")
@role_required(*STAFF)
def index():
    """Trang Vi phạm & Phạt: tổng quan, danh sách phạt, thông báo."""
    status = request.args.get("status", "unpaid")
    return render_template(
        "penalties/index.html",
        summary=models.summary(),
        penalties=models.list_penalties(status or None),
        notifications=models.list_notifications(),
        status=status,
    )


@penalties_bp.route("/scan", methods=["POST"])
@role_required(*STAFF)
def scan():
    """Chạy ngay việc quét quá hạn, tính phạt và gửi email nhắc."""
    r = services.run_scan()
    msg = (f"Đã quét: {r['overdue_loans']} sách quá hạn, {r['new_penalties']} phiếu phạt mới, "
           f"{r['overdue_notices']} nhắc quá hạn, {r['due_soon_notices']} nhắc sắp đến hạn, "
           f"{r['locked_cards']} thẻ bị khóa.")
    e = r["email"]
    if e:
        msg += f" Email: {e['sent']} đã gửi, {e['failed']} lỗi, {e['skipped']} bỏ qua (bạn đọc không có email)"
        if e["pending"]:
            msg += f", {e['pending']} đang chờ vì chưa cấu hình SMTP"
        msg += "."
    flash(msg, "info")
    return redirect(url_for("penalties.index"))


@penalties_bp.route("/<int:penalty_id>/pay", methods=["POST"])
@role_required(*STAFF)
def pay(penalty_id):
    try:
        services.pay_penalty(penalty_id)
        flash("Đã ghi nhận thu phạt.", "success")
    except ServiceError as err:
        flash(str(err), "danger")
    return redirect(url_for("penalties.index", status=request.args.get("status", "unpaid")))


@penalties_bp.route("/<int:penalty_id>/waive", methods=["POST"])
@role_required(*STAFF)
def waive(penalty_id):
    try:
        services.waive_penalty(penalty_id)
        flash("Đã miễn phạt.", "info")
    except ServiceError as err:
        flash(str(err), "danger")
    return redirect(url_for("penalties.index", status=request.args.get("status", "unpaid")))


@penalties_bp.route("/my")
@login_required
def my():
    """Bạn đọc xem thông báo và tiền phạt của chính mình."""
    reader_id = models.get_reader_id_by_user(session["user"]["id"])
    if reader_id is None:
        flash("Tài khoản này chưa có hồ sơ bạn đọc.", "warning")
        return redirect(url_for("auth.index"))
    return render_template(
        "penalties/my.html",
        penalties=models.list_reader_penalties(reader_id),
        notifications=models.list_notifications(reader_id),
    )


@penalties_bp.route("/my/<int:notification_id>/read", methods=["POST"])
@login_required
def read(notification_id):
    reader_id = models.get_reader_id_by_user(session["user"]["id"])
    if reader_id is not None:
        models.mark_read(reader_id, notification_id)
    return redirect(url_for("penalties.my"))
