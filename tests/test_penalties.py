"""Kiểm thử Penalties trên bảng mượn/trả của Circulation (borrow_slips / borrow_details).
Cần MySQL (database riêng ued_library_test, xem conftest.py). Chạy: pytest tests/test_penalties.py -v"""
import os
import re
from datetime import date, timedelta
from pathlib import Path

os.environ["DB_NAME"] = "ued_library_test"

import pymysql
import pytest

from app import create_app
from app.config import Config
from app.db import get_db_connection
from app.modules.circulation import services as circulation
from app.modules.penalties import emailer, services as pen
from app.modules.penalties.services import ServiceError

TODAY = date(2026, 12, 17)
DB_DIR = Path(__file__).resolve().parents[1] / "database"
SCHEMAS = ["schema.sql", "books_schema.sql", "circulation_schema.sql", "penalties_schema.sql"]
TABLES = ["notifications", "penalties", "reservations", "borrow_details", "borrow_slips",
          "readers", "users", "book_authors", "book_copies", "book_titles", "authors",
          "categories", "faculties"]


def _conn(database=None):
    return pymysql.connect(host=Config.DB_HOST, port=Config.DB_PORT, user=Config.DB_USER,
                           password=Config.DB_PASSWORD, database=database, charset="utf8mb4",
                           autocommit=True)


@pytest.fixture()
def app():
    conn = _conn()
    with conn.cursor() as cur:
        cur.execute("CREATE DATABASE IF NOT EXISTS ued_library_test "
                    "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
    conn.close()
    conn = _conn("ued_library_test")
    with conn.cursor() as cur:
        cur.execute("SET FOREIGN_KEY_CHECKS = 0")
        for table in TABLES:
            cur.execute(f"DROP TABLE IF EXISTS {table}")
        cur.execute("SET FOREIGN_KEY_CHECKS = 1")
        for name in SCHEMAS:
            text = re.sub(r"--.*", "", (DB_DIR / name).read_text(encoding="utf-8"))
            for stmt in text.split(";"):
                if stmt.strip() and not re.match(r"\s*(CREATE DATABASE|USE)\b", stmt, re.I):
                    cur.execute(stmt)
    conn.close()
    flask_app = create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.app_context():
        yield flask_app


@pytest.fixture()
def client(app):
    return app.test_client()


def sql(query, params=()):
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(query, params)
            rows = cur.fetchall()
            sql.last_id = cur.lastrowid
        conn.commit()
        return rows
    finally:
        conn.close()


def make_reader(code="SV001", email="sv001@example.com"):
    sql("INSERT INTO users (username, password_hash, full_name, role) VALUES (%s,'x',%s,'student')",
        (code, f"Bạn đọc {code}"))
    uid = sql.last_id
    sql("INSERT INTO readers (user_id, reader_code, reader_type, full_name, email, card_number, "
        "card_issued_date, card_expiry_date) VALUES (%s,%s,'student',%s,%s,%s,%s,%s)",
        (uid, code, f"Bạn đọc {code}", email, f"CARD-{code}", date(2026, 1, 1), date(2027, 12, 31)))
    return sql.last_id


@pytest.fixture()
def reader(app):
    return make_reader()


@pytest.fixture()
def copies(app):
    sql("INSERT INTO book_titles (title) VALUES ('Giải tích 1')")
    tid = sql.last_id
    ids = []
    for i in range(1, 4):
        sql("INSERT INTO book_copies (title_id, barcode, price, status) VALUES (%s,%s,100000,'borrowed')",
            (tid, f"B00{i}"))
        ids.append(sql.last_id)
    return ids


def lend(reader_id, copy_id, due_in_days):
    """Tạo phiếu mượn + chi tiết giống Circulation: hạn trả = hôm nay + due_in_days (âm = quá hạn)."""
    due = TODAY + timedelta(days=due_in_days)
    sql("INSERT INTO borrow_slips (reader_id, borrowed_at, due_date) VALUES (%s,%s,%s)",
        (reader_id, due - timedelta(days=14), due))
    slip = sql.last_id
    sql("INSERT INTO borrow_details (borrow_slip_id, copy_id, due_date) VALUES (%s,%s,%s)",
        (slip, copy_id, due))
    return sql.last_id


def give_back(detail_id, on_day):
    """Trả sách đúng như circulation.return_book: ghi returned_at và fine_amount."""
    due = sql("SELECT due_date FROM borrow_details WHERE id=%s", (detail_id,))[0]["due_date"]
    fine = circulation.calculate_fine(due, on_day)
    sql("UPDATE borrow_details SET returned_at=%s, fine_amount=%s WHERE id=%s", (on_day, fine, detail_id))
    return fine


# ----------------------------- Quét quá hạn -----------------------------
def test_scan_creates_penalty_from_borrow_details_without_duplicates(reader, copies):
    lend(reader, copies[0], -3)                 # quá hạn 3 ngày
    lend(make_reader("SV004", "d@x.vn"), copies[1], +5)   # còn hạn
    first = pen.run_scan(TODAY, send_emails=False)
    assert first["overdue_loans"] == 1 and first["new_penalties"] == 1
    row = sql("SELECT days_overdue, amount, status FROM penalties")[0]
    assert (row["days_overdue"], int(row["amount"]), row["status"]) == (3, 3000, "unpaid")

    again = pen.run_scan(TODAY, send_emails=False)
    assert again["new_penalties"] == 0 and again["overdue_notices"] == 0
    assert sql("SELECT COUNT(*) AS n FROM penalties")[0]["n"] == 1

    pen.run_scan(TODAY + timedelta(days=2), send_emails=False)    # 2 ngày sau tiền tăng
    assert int(sql("SELECT amount FROM penalties")[0]["amount"]) == 5000
    assert sql("SELECT COUNT(*) AS n FROM penalties")[0]["n"] == 1


def test_fine_rate_matches_circulation(app):
    assert app.config["FINE_PER_DAY"] == circulation.FINE_PER_DAY


def test_returned_late_loan_is_synced_with_circulation_fine(reader, copies):
    detail = lend(reader, copies[0], -4)
    pen.run_scan(TODAY - timedelta(days=1), send_emails=False)    # đang quá hạn 3 ngày
    fine = give_back(detail, TODAY)                               # trả trễ 4 ngày
    assert fine == 4000
    r = pen.run_scan(TODAY, send_emails=False)
    assert r["overdue_loans"] == 0
    row = sql("SELECT days_overdue, amount FROM penalties")[0]
    assert (row["days_overdue"], int(row["amount"])) == (4, 4000)     # khớp fine_amount, không trùng
    assert sql("SELECT COUNT(*) AS n FROM penalties")[0]["n"] == 1
    assert sql("SELECT COUNT(*) AS n FROM notifications WHERE type='fine'")[0]["n"] == 1


def test_returned_late_without_prior_scan_still_creates_penalty(reader, copies):
    detail = lend(reader, copies[0], -2)
    give_back(detail, TODAY)
    assert pen.run_scan(TODAY, send_emails=False)["new_penalties"] == 1
    assert pen.run_scan(TODAY, send_emails=False)["new_penalties"] == 0


def test_on_time_return_has_no_penalty(reader, copies):
    give_back(lend(reader, copies[0], +1), TODAY)
    assert pen.run_scan(TODAY, send_emails=False)["new_penalties"] == 0


def test_scan_due_soon_notice_once(reader, copies):
    lend(reader, copies[0], +1)
    assert pen.run_scan(TODAY, send_emails=False)["due_soon_notices"] == 1
    assert pen.run_scan(TODAY, send_emails=False)["due_soon_notices"] == 0


def test_scan_locks_card_after_threshold(reader, copies):
    lend(reader, copies[0], -31)
    assert pen.run_scan(TODAY, send_emails=False)["locked_cards"] == 1
    assert sql("SELECT card_status FROM readers")[0]["card_status"] == "locked"
    assert pen.run_scan(TODAY, send_emails=False)["locked_cards"] == 0


def test_pay_only_after_book_returned(reader, copies):
    detail = lend(reader, copies[0], -3)
    pen.run_scan(TODAY, send_emails=False)
    pid = sql("SELECT id FROM penalties")[0]["id"]
    with pytest.raises(ServiceError, match="chưa được trả"):
        pen.pay_penalty(pid)
    give_back(detail, TODAY)
    pen.run_scan(TODAY, send_emails=False)          # cập nhật số tiền chốt rồi mới thu
    pen.pay_penalty(pid)
    assert sql("SELECT status FROM penalties")[0]["status"] == "paid"
    with pytest.raises(ServiceError, match="đã được xử lý"):
        pen.waive_penalty(pid)


# ----------------------------- Email -----------------------------
class FakeSMTP:
    sent, fail = [], False

    def __init__(self, host, port, timeout=None, context=None): pass
    def ehlo(self): pass
    def starttls(self, context=None): pass
    def login(self, u, p): pass
    def quit(self): pass

    def send_message(self, msg):
        if FakeSMTP.fail:
            raise OSError("connection refused")
        FakeSMTP.sent.append(msg)


@pytest.fixture()
def smtp(app, monkeypatch):
    FakeSMTP.sent, FakeSMTP.fail = [], False
    monkeypatch.setattr(emailer.smtplib, "SMTP", FakeSMTP)
    app.config.update(MAIL_SERVER="smtp.test", MAIL_SENDER="lib@ued.test",
                      MAIL_USERNAME="lib@ued.test", MAIL_PASSWORD="pw")
    return FakeSMTP


def test_without_smtp_notifications_stay_stored_and_pending(reader, copies):
    lend(reader, copies[0], -3)
    r = pen.run_scan(TODAY)
    assert r["email"] == {"sent": 0, "failed": 0, "skipped": 0, "pending": 1}
    assert sql("SELECT email_status FROM notifications")[0]["email_status"] == "pending"


def test_real_email_sent_with_vietnamese_content(reader, copies, smtp):
    lend(reader, copies[0], -3)
    assert pen.run_scan(TODAY)["email"]["sent"] == 1
    msg = smtp.sent[0]
    assert msg["To"] == "sv001@example.com" and "quá hạn" in msg["Subject"]
    assert "Giải tích 1" in msg.get_content()
    assert sql("SELECT email_status FROM notifications")[0]["email_status"] == "sent"


def test_failed_email_is_retried_on_next_scan(reader, copies, smtp):
    lend(reader, copies[0], -3)
    smtp.fail = True
    assert pen.run_scan(TODAY)["email"]["failed"] == 1
    assert "connection refused" in sql("SELECT email_error FROM notifications")[0]["email_error"]
    smtp.fail = False
    assert pen.run_scan(TODAY)["email"]["sent"] == 1 and len(smtp.sent) == 1


def test_reader_without_email_is_skipped(app, copies, smtp):
    lend(make_reader("SV050", None), copies[0], -3)
    assert pen.run_scan(TODAY)["email"]["skipped"] == 1 and not smtp.sent


def test_emails_sent_later_once_smtp_configured(app, reader, copies, smtp):
    app.config["MAIL_SERVER"] = ""
    lend(reader, copies[0], -3)
    pen.run_scan(TODAY)
    assert not smtp.sent
    app.config["MAIL_SERVER"] = "smtp.test"
    assert pen.run_scan(TODAY)["email"]["sent"] == 1


# ----------------------------- Giao diện -----------------------------
def test_pages_render_and_scan_button(client, reader, copies):
    lend(reader, copies[0], -3)
    with client.session_transaction() as s:
        s["user"] = {"id": 1, "username": "tt", "full_name": "Thủ thư", "role": "librarian"}
    assert client.get("/penalties/").status_code == 200
    r = client.post("/penalties/scan", follow_redirects=True)
    assert "phiếu phạt mới" in r.get_data(as_text=True)
    assert "Giải tích 1" in client.get("/penalties/").get_data(as_text=True)


def test_penalty_pages_require_staff(client):
    assert client.get("/penalties/").status_code in (302, 403)
