"""Lớp Controller cho mô-đun Books."""

from flask import Blueprint, render_template

books_bp = Blueprint("books", __name__)


@books_bp.route("/")
def index():
    """Trang chính mô-đun Quản lý Sách & Giáo trình."""
    return render_template("books/index.html")
