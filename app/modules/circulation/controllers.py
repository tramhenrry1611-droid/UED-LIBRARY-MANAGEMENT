"""Lớp Controller cho mô-đun Circulation."""

from flask import Blueprint, render_template

circulation_bp = Blueprint("circulation", __name__)


@circulation_bp.route("/")
def index():
    """Trang chính mô-đun Mượn – Trả – Gia hạn."""
    return render_template("circulation/index.html")
