"""Lớp Controller cho mô-đun Auth."""

from flask import Blueprint, render_template

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/")
def index():
    """Trang chính mô-đun Tài khoản & Bạn đọc UED."""
    return render_template("auth/index.html")
