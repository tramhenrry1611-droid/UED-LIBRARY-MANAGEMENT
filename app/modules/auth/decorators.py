"""Decorator kiểm tra đăng nhập và phân quyền dùng chung cho cả 5 mô-đun."""

from functools import wraps
from flask import flash, redirect, session, url_for


def login_required(view):
    """Yêu cầu người dùng phải đăng nhập trước khi truy cập."""
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("user"):
            flash("Vui lòng đăng nhập để tiếp tục.", "warning")
            return redirect(url_for("auth.login"))
        return view(*args, **kwargs)

    return wrapped


def role_required(*allowed_roles: str):
    """Chỉ cho phép các vai trò được liệt kê (vd: 'admin', 'librarian') truy cập."""
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            user = session.get("user")
            if not user:
                flash("Vui lòng đăng nhập để tiếp tục.", "warning")
                return redirect(url_for("auth.login"))
            if user.get("role") not in allowed_roles:
                flash("Bạn không có quyền thực hiện chức năng này.", "danger")
                return redirect(url_for("auth.profile"))
            return view(*args, **kwargs)

        return wrapped

    return decorator
