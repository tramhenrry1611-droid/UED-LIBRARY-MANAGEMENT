"""Tiện ích kết nối MySQL dùng chung cho 5 mô-đun."""

import certifi
import pymysql
from flask import current_app


def get_db_connection(use_database: bool = True) -> pymysql.connections.Connection:
    """Tạo kết nối tới cơ sở dữ liệu MySQL/TiDB theo cấu hình hiện tại."""
    kwargs: dict = {
        "host": current_app.config["DB_HOST"],
        "port": current_app.config["DB_PORT"],
        "user": current_app.config["DB_USER"],
        "password": current_app.config["DB_PASSWORD"],
        "cursorclass": pymysql.cursors.DictCursor,
        "charset": "utf8mb4",
    }
    if use_database:
        kwargs["database"] = current_app.config["DB_NAME"]
    if current_app.config.get("DB_SSL"):
        ca_path = current_app.config.get("DB_SSL_CA") or certifi.where()
        kwargs["ssl_ca"] = ca_path

    return pymysql.connect(**kwargs)
