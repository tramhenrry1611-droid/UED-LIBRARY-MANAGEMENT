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

    # --- Quy định phạt & thông báo (module penalties) ---
    FINE_PER_DAY = int(os.environ.get("FINE_PER_DAY", "1000"))       # VNĐ/ngày/cuốn, khớp circulation.services.FINE_PER_DAY
    DUE_SOON_DAYS = int(os.environ.get("DUE_SOON_DAYS", "2"))        # nhắc trước hạn n ngày
    LOCK_AFTER_DAYS = int(os.environ.get("LOCK_AFTER_DAYS", "30"))   # quá hạn > n ngày thì khóa thẻ

    # --- Gửi email thật qua SMTP (để trống MAIL_SERVER = chỉ lưu thông báo trong hệ thống) ---
    MAIL_SERVER = os.environ.get("MAIL_SERVER", "")
    MAIL_PORT = int(os.environ.get("MAIL_PORT", "587"))
    MAIL_USE_TLS = os.environ.get("MAIL_USE_TLS", "true").lower() == "true"    # STARTTLS (cổng 587)
    MAIL_USE_SSL = os.environ.get("MAIL_USE_SSL", "false").lower() == "true"   # SSL trực tiếp (cổng 465)
    MAIL_USERNAME = os.environ.get("MAIL_USERNAME", "")
    MAIL_PASSWORD = os.environ.get("MAIL_PASSWORD", "")
    MAIL_SENDER = os.environ.get("MAIL_SENDER", "") or os.environ.get("MAIL_USERNAME", "")
    MAIL_SENDER_NAME = os.environ.get("MAIL_SENDER_NAME", "Thư viện UED")
