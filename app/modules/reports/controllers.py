"""Lớp Controller cho mô-đun Reports."""

from flask import Blueprint, render_template

reports_bp = Blueprint("reports", __name__)


@reports_bp.route("/")
def index():
    """Trang Dashboard tổng quan Thư viện UED."""
    return render_template("reports/index.html")
