"""Fixture kiểm thử cho các test của mô-đun books.

Cần MySQL đang chạy. Test dùng database riêng `ued_library_test` (tự tạo), KHÔNG đụng
database thật. Kết nối lấy từ DB_HOST / DB_USER / DB_PASSWORD trong .env.
"""
import os
import re
from pathlib import Path

# Phải đặt TRƯỚC khi import app (Config đọc biến môi trường lúc import)
os.environ["DB_NAME"] = "ued_library_test"

import pymysql
import pytest

from app import create_app
from app.config import Config

SCHEMA = Path(__file__).resolve().parents[1] / "database" / "books_schema.sql"
BOOK_TABLES = ["book_authors", "book_copies", "book_titles", "authors", "categories", "faculties"]


def _admin_conn(database=None):
    return pymysql.connect(host=Config.DB_HOST, port=Config.DB_PORT, user=Config.DB_USER,
                           password=Config.DB_PASSWORD, database=database, charset="utf8mb4",
                           autocommit=True)


@pytest.fixture(scope="session")
def _create_test_database():
    conn = _admin_conn()
    with conn.cursor() as cur:
        cur.execute("CREATE DATABASE IF NOT EXISTS ued_library_test "
                    "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
    conn.close()


@pytest.fixture()
def app(_create_test_database):
    conn = _admin_conn("ued_library_test")
    with conn.cursor() as cur:
        cur.execute("SET FOREIGN_KEY_CHECKS = 0")
        for table in BOOK_TABLES:
            cur.execute(f"DROP TABLE IF EXISTS {table}")
        cur.execute("SET FOREIGN_KEY_CHECKS = 1")
        sql = re.sub(r"--.*", "", SCHEMA.read_text(encoding="utf-8"))
        for statement in sql.split(";"):
            if statement.strip():
                cur.execute(statement)
    conn.close()
    flask_app = create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.app_context():
        yield flask_app


@pytest.fixture()
def client(app):
    return app.test_client()
