"""Lớp Controller cho mô-đun Auth (Đăng nhập, Phân quyền, Bạn đọc & Thẻ UED)."""

import pymysql
from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash

from app.modules.auth.decorators import login_required, role_required
from app.modules.auth.models import (
    create_reader_account,
    extend_card_expiry,
    get_reader_profile,
    get_user_by_username,
    list_faculties,
    list_readers,
    toggle_card_status,
    update_reader_profile,
    update_user_password,
)

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/")
def index():
    """Điều hướng theo vai trò người dùng hiện tại."""
    user = session.get("user")
    if not user:
        return redirect(url_for("auth.login"))
    if user.get("role") in ("admin", "librarian"):
        return redirect(url_for("auth.readers"))
    return redirect(url_for("auth.profile"))


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    """Đăng nhập hệ thống Thư viện UED."""
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        user = get_user_by_username(username)

        if not user or not check_password_hash(user["password_hash"], password):
            flash("Sai tên đăng nhập hoặc mật khẩu.", "danger")
            return render_template("auth/login.html")

        if not user["is_active"]:
            flash("Tài khoản đã bị vô hiệu hóa.", "danger")
            return render_template("auth/login.html")

        session["user"] = {
            "id": user["id"],
            "username": user["username"],
            "full_name": user["full_name"],
            "role": user["role"],
        }
        flash(f"Xin chào, {user['full_name']}!", "success")
        if user["role"] in ("admin", "librarian"):
            return redirect(url_for("reports.index"))
        return redirect(url_for("auth.profile"))

    return render_template("auth/login.html")


@auth_bp.route("/logout")
def logout():
    """Đăng xuất khỏi phiên làm việc."""
    session.pop("user", None)
    flash("Đã đăng xuất.", "info")
    return redirect(url_for("auth.login"))


@auth_bp.route("/profile")
@login_required
def profile():
    """Xem hồ sơ cá nhân và thẻ thư viện của tài khoản đang đăng nhập."""
    user_id = session["user"]["id"]
    profile_data = get_reader_profile(user_id)
    return render_template("auth/profile.html", profile=profile_data)


@auth_bp.route("/profile/update", methods=["POST"])
@login_required
def update_profile():
    """Nhận dữ liệu từ form trang hồ sơ và cập nhật vào MySQL."""
    user_id = session["user"]["id"]
    full_name = request.form.get("full_name", "").strip()
    email = request.form.get("email", "").strip()
    phone = request.form.get("phone", "").strip()

    if not full_name:
        flash("Họ và tên không được để trống.", "warning")
        return redirect(url_for("auth.profile"))

    try:
        update_reader_profile(user_id, full_name, email, phone)
        session["user"]["full_name"] = full_name
        session.modified = True
        flash("Đã cập nhật hồ sơ thành công!", "success")
    except pymysql.err.IntegrityError:
        flash("Email này đã được sử dụng bởi tài khoản khác.", "danger")

    return redirect(url_for("auth.profile"))


@auth_bp.route("/profile/password", methods=["POST"])
@login_required
def change_password():
    """Kiểm tra mật khẩu hiện tại và lưu mật khẩu mới vào MySQL."""
    user_id = session["user"]["id"]
    current_password = request.form.get("current_password", "")
    new_password = request.form.get("new_password", "")
    confirm_password = request.form.get("confirm_password", "")

    if not current_password or not new_password or not confirm_password:
        flash("Vui lòng nhập đầy đủ mật khẩu hiện tại, mật khẩu mới và xác nhận.", "warning")
        return redirect(url_for("auth.profile"))

    if len(new_password) < 6:
        flash("Mật khẩu mới phải có ít nhất 6 ký tự.", "warning")
        return redirect(url_for("auth.profile"))

    if new_password != confirm_password:
        flash("Xác nhận mật khẩu mới không khớp.", "danger")
        return redirect(url_for("auth.profile"))

    user = get_user_by_username(session["user"]["username"])
    if not user or not check_password_hash(user["password_hash"], current_password):
        flash("Mật khẩu hiện tại không đúng.", "danger")
        return redirect(url_for("auth.profile"))

    update_user_password(user_id, new_password)
    flash("Đã đổi mật khẩu thành công! Lần đăng nhập sau hãy dùng mật khẩu mới.", "success")
    return redirect(url_for("auth.profile"))


@auth_bp.route("/readers")
@role_required("admin", "librarian")
def readers():
    """Trang quản lý bạn đọc và thẻ thư viện (dành cho Thủ thư / Admin)."""
    keyword = request.args.get("q", "")
    return render_template(
        "auth/readers.html",
        readers=list_readers(keyword),
        faculties=list_faculties(),
        keyword=keyword,
    )


@auth_bp.route("/readers/create", methods=["POST"])
@role_required("admin", "librarian")
def create_reader():
    """Thêm bạn đọc UED mới và tự động cấp thẻ thư viện."""
    username = request.form.get("username", "").strip()
    password = request.form.get("password", "").strip() or "123456"
    full_name = request.form.get("full_name", "").strip()
    email = request.form.get("email", "").strip()
    reader_code = request.form.get("reader_code", "").strip()
    reader_type = request.form.get("reader_type", "student")
    faculty_raw = request.form.get("faculty_id", "").strip()
    faculty_id = int(faculty_raw) if faculty_raw.isdigit() else None
    class_name = request.form.get("class_name", "").strip()
    phone = request.form.get("phone", "").strip()

    if not username or not full_name or not reader_code:
        flash("Vui lòng nhập đầy đủ Tên đăng nhập, Họ tên và Mã SV/CB.", "warning")
        return redirect(url_for("auth.readers"))

    try:
        card_number = create_reader_account(
            username=username,
            password=password,
            full_name=full_name,
            email=email,
            reader_code=reader_code,
            reader_type=reader_type,
            faculty_id=faculty_id,
            class_name=class_name,
            phone=phone,
        )
        flash(f"Đã tạo bạn đọc {full_name} và cấp thẻ {card_number}.", "success")
    except pymysql.err.IntegrityError:
        flash("Tên đăng nhập, Email hoặc Mã SV/CB đã tồn tại trong hệ thống.", "danger")

    return redirect(url_for("auth.readers"))


@auth_bp.route("/cards/<int:card_id>/toggle", methods=["POST"])
@role_required("admin", "librarian")
def toggle_card(card_id: int):
    """Khóa hoặc mở khóa thẻ thư viện."""
    new_status = toggle_card_status(card_id)
    if new_status is None:
        flash("Không tìm thấy thẻ thư viện.", "danger")
    else:
        label = "đã khóa" if new_status == "locked" else "đã mở khóa"
        flash(f"Thẻ thư viện {label}.", "info")
    return redirect(url_for("auth.readers"))


@auth_bp.route("/cards/<int:card_id>/extend", methods=["POST"])
@role_required("admin", "librarian")
def extend_card(card_id: int):
    """Gia hạn thẻ thư viện thêm 1 năm."""
    new_expiry = extend_card_expiry(card_id)
    if new_expiry is None:
        flash("Không tìm thấy thẻ thư viện.", "danger")
    else:
        flash(f"Đã gia hạn thẻ đến ngày {new_expiry.strftime('%d/%m/%Y')}.", "success")
    return redirect(url_for("auth.readers"))