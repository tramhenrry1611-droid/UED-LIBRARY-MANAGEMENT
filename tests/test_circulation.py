"""Kiểm thử luật nghiệp vụ của mô-đun circulation (không cần MySQL)."""

from datetime import date, timedelta

import pytest

from app import create_app
from app.modules.circulation import services
from app.modules.circulation.services import ServiceError


def _reader(reader_type="student"):
    """Tạo bạn đọc mẫu cho các kiểm thử nghiệp vụ."""
    return {
        "reader_id": 8,
        "reader_type": reader_type,
        "card_status": "active",
        "card_expiry_date": date.today() + timedelta(days=100),
    }


def test_issue_loan_success_for_student(monkeypatch):
    """Lập phiếu thành công với hạn trả và hạn mức theo quy định sinh viên."""
    created = {}
    monkeypatch.setattr(services.models, "get_reader", lambda _reader_id: _reader())
    monkeypatch.setattr(services.models, "active_loan_count", lambda _reader_id: 1)

    def create(reader_id, barcodes, due_date, issued_by, limit):
        created.update(reader_id=reader_id, barcodes=barcodes, due_date=due_date,
                       issued_by=issued_by, limit=limit)
        return 42

    monkeypatch.setattr(services.models, "create_loan", create)
    slip_id = services.issue_loan(8, [" A-1 ", "A-1", "B-2"], issued_by=3)

    assert slip_id == 42
    assert created["reader_id"] == 8
    assert created["barcodes"] == ["A-1", "B-2"]
    assert created["due_date"] == date.today() + timedelta(days=14)
    assert created["limit"] == 5


@pytest.mark.parametrize(
    ("reader_type", "active", "limit"),
    [("student", 5, 5), ("lecturer", 10, 10)],
)
def test_block_borrowing_over_reader_limit(monkeypatch, reader_type, active, limit):
    """Chặn mượn vượt hạn mức của sinh viên và giảng viên."""
    monkeypatch.setattr(services.models, "get_reader", lambda _reader_id: _reader(reader_type))
    monkeypatch.setattr(services.models, "active_loan_count", lambda _reader_id: active)
    monkeypatch.setattr(
        services.models, "create_loan",
        lambda *_args: pytest.fail("Không được ghi phiếu khi vượt hạn mức"),
    )

    with pytest.raises(ServiceError, match=f"{active}/{limit}"):
        services.issue_loan(8, ["A-1"])


def test_return_on_time_has_no_fine(monkeypatch):
    """Trả đúng hạn không phát sinh tiền phạt."""
    due = date(2026, 12, 20)
    monkeypatch.setattr(
        services.models, "get_detail",
        lambda _detail_id: {"returned_at": None, "due_date": due},
    )
    monkeypatch.setattr(
        services.models, "return_item",
        lambda _id, returned_at, fine, _due: {"fine_amount": fine, "returned_at": returned_at},
    )

    result = services.return_book(17, due)
    assert result["fine_amount"] == 0


def test_return_late_calculates_daily_fine(monkeypatch):
    """Trả quá hạn tính 1.000 đồng cho mỗi ngày."""
    due = date(2026, 12, 20)
    returned = due + timedelta(days=3)
    monkeypatch.setattr(
        services.models, "get_detail",
        lambda _detail_id: {"returned_at": None, "due_date": due},
    )
    monkeypatch.setattr(
        services.models, "return_item",
        lambda _id, _returned_at, fine, _due: {"fine_amount": fine},
    )

    assert services.return_book(17, returned)["fine_amount"] == 3000


def test_renew_success_and_refusal_when_reserved(monkeypatch):
    """Gia hạn thành công khi không có hàng đợi và từ chối khi có giữ chỗ."""
    due = date.today() + timedelta(days=2)
    monkeypatch.setattr(
        services.models, "get_detail",
        lambda _detail_id: {
            "returned_at": None, "renewal_count": 0, "title_id": 12,
            "due_date": due, "reader_type": "student",
        },
    )
    monkeypatch.setattr(services.models, "has_active_reservation", lambda _title_id: False)
    monkeypatch.setattr(services.models, "renew_item", lambda _id, _date: True)
    assert services.renew_book(17) == due + timedelta(days=14)

    monkeypatch.setattr(services.models, "has_active_reservation", lambda _title_id: True)
    with pytest.raises(ServiceError, match="đặt giữ chỗ"):
        services.renew_book(17)


def test_online_reservation_and_cancellation(monkeypatch):
    """Chuyển tiếp thao tác đăng ký và hủy giữ chỗ tới model."""
    calls = []
    monkeypatch.setattr(services.models, "get_reader", lambda _reader_id: _reader())
    monkeypatch.setattr(services.models, "create_reservation", lambda r, t: calls.append((r, t)) or 23)
    monkeypatch.setattr(services.models, "cancel_reservation", lambda hold, reader: calls.append((hold, reader)) or True)

    assert services.reserve_title(8, 12) == 23
    services.cancel_hold(23, 8)
    assert calls == [(8, 12), (23, 8)]


def test_circulation_routes_are_registered():
    """Blueprint đăng ký đủ các route giao diện và API AJAX."""
    app = create_app()
    rules = {rule.endpoint for rule in app.url_map.iter_rules()}
    assert {
        "circulation.index", "circulation.new_loan", "circulation.return_page",
        "circulation.reservations", "circulation.create_reservation",
        "circulation.cancel_reservation", "circulation.renew_book",
        "circulation.api_readers", "circulation.api_copy",
        "circulation.api_reader_limit",
    }.issubset(rules)


def test_circulation_page_renders_navigation_without_build_errors(monkeypatch):
    """Render trang lưu thông với navbar và liên kết hợp lệ."""
    monkeypatch.setattr(services.models, "list_loans", lambda *_args, **_kwargs: [])
    app = create_app()
    app.config.update(TESTING=True)
    with app.test_client() as client:
        with client.session_transaction() as session:
            session["user"] = {"id": 8, "role": "librarian"}
        response = client.get("/circulation/")

    assert response.status_code == 200
    assert b"L\xe1\xba\xadp phi\xe1\xba\xbfu m\xc6\xb0\xe1\xbb\xa3n" in response.data
