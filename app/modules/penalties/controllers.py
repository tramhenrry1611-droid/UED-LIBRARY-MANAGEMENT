"""Lớp Controller cho mô-đun Penalties."""

from flask import Blueprint, render_template

penalties_bp = Blueprint("penalties", __name__)


@penalties_bp.route("/")
def index():
    """Trang chính mô-đun Vi phạm & Phạt quá hạn."""
    return render_template("penalties/index.html")
