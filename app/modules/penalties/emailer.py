"""Gửi email thật qua SMTP cho thông báo của thư viện.

Cấu hình bằng biến môi trường MAIL_* (xem .env.example). Nếu MAIL_SERVER để trống thì hệ thống
chỉ lưu thông báo trong CSDL (email_status = 'skipped') như trước đây, không báo lỗi.
"""

import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formataddr


def is_configured(config) -> bool:
    return bool(config.get("MAIL_SERVER") and config.get("MAIL_SENDER"))


def send_email(config, to_address: str, subject: str, body: str) -> None:
    """Gửi 1 email văn bản thuần (UTF-8). Ném exception (smtplib.SMTPException/OSError) nếu lỗi."""
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = formataddr((config["MAIL_SENDER_NAME"], config["MAIL_SENDER"]))
    msg["To"] = to_address
    msg.set_content(body, charset="utf-8")

    host, port = config["MAIL_SERVER"], config["MAIL_PORT"]
    if config.get("MAIL_USE_SSL"):
        server = smtplib.SMTP_SSL(host, port, timeout=20, context=ssl.create_default_context())
    else:
        server = smtplib.SMTP(host, port, timeout=20)
    try:
        server.ehlo()
        if config.get("MAIL_USE_TLS") and not config.get("MAIL_USE_SSL"):
            server.starttls(context=ssl.create_default_context())
            server.ehlo()
        if config.get("MAIL_USERNAME"):
            server.login(config["MAIL_USERNAME"], config["MAIL_PASSWORD"])
        server.send_message(msg)
    finally:
        try:
            server.quit()
        except Exception:
            pass
