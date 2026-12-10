"""Cấu hình ứng dụng và kết nối MySQL từ biến môi trường."""

import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    """Cấu hình chung cho môi trường phát triển và triển khai Cloud."""

    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-key-ued-library")
    DB_HOST = os.environ.get("DB_HOST", "localhost")
    DB_PORT = int(os.environ.get("DB_PORT", "3306"))
    DB_USER = os.environ.get("DB_USER", "root")
    DB_PASSWORD = os.environ.get("DB_PASSWORD", "")
    DB_NAME = os.environ.get("DB_NAME", "ued_library")
    DB_SSL = os.environ.get("DB_SSL", "false").lower() in ("1", "true", "yes")
    DB_SSL_CA = os.environ.get("DB_SSL_CA", "")
