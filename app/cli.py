"""Lệnh dòng lệnh: chạy quét quá hạn bằng cron / Render Cron Job.

    flask --app run scan-overdue            # quét + tạo phạt + gửi email
    flask --app run scan-overdue --no-email # chỉ quét, không gửi email
"""

import click
from flask import Flask


def register_cli(app: Flask) -> None:
    @app.cli.command("scan-overdue")
    @click.option("--no-email", is_flag=True, help="Chỉ quét và lưu thông báo, không gửi email.")
    def scan_overdue(no_email):
        from app.modules.penalties.services import run_scan

        r = run_scan(send_emails=not no_email)
        click.echo(f"Sách quá hạn: {r['overdue_loans']} | phiếu phạt mới: {r['new_penalties']} | "
                   f"nhắc quá hạn: {r['overdue_notices']} | nhắc sắp hạn: {r['due_soon_notices']} | "
                   f"thẻ bị khóa: {r['locked_cards']}")
        if r["email"]:
            e = r["email"]
            click.echo(f"Email: {e['sent']} đã gửi, {e['failed']} lỗi, {e['skipped']} bỏ qua (không có email), "
                   f"{e['pending']} chờ (chưa cấu hình SMTP)")
