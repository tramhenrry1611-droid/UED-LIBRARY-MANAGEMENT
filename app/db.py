"""Tiện ích kết nối MySQL dùng chung cho 5 mô-đun."""

import pymysql
from flask import current_app


def get_db_connection() -> pymysql.connections.Connection:
    """Tạo kết nối tới cơ sở dữ liệu MySQL theo cấu hình hiện tại."""
    return pymysql.connect(
        host=current_app.config["DB_HOST"],
        port=current_app.config["DB_PORT"],
        user=current_app.config["DB_USER"],
        password=current_app.config["DB_PASSWORD"],
        database=current_app.config["DB_NAME"],
        cursorclass=pymysql.cursors.DictCursor,
        charset="utf8mb4",
    )
