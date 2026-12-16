"""Route HTML và API JSON cho nghiệp vụ lưu thông."""

from functools import wraps

from flask import (
    Blueprint, abort, current_app, flash, jsonify, redirect, render_template,
    request, session, url_for,
)
from werkzeug.exceptions import HTTPException

from . import models, services
from .services import ServiceError


circulation_bp = Blueprint("circulation", __name__)
STAFF_ROLES = ("admin", "librarian")


def _current_user() -> dict | None:
    """Lấy tài khoản đã đăng nhập từ phiên Flask."""
    user = session.get("user")
    return user if isinstance(user, dict) else None


def _login_required(view):
    """Chặn truy cập nghiệp vụ cần tài khoản nếu chưa đăng nhập."""
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not _current_user():
            return redirect(url_for("auth.login", next=request.full_path))
        return view(*args, **kwargs)
    return wrapped


def _staff_required(view):
    """Chỉ cho phép thủ thư hoặc quản trị viên thao tác tại quầy."""
    @wraps(view)
    def wrapped(*args, **kwargs):
        user = _current_user()
        if not user:
            return redirect(url_for("auth.login", next=request.full_path))
        if user.get("role") not in STAFF_ROLES:
            abort(403)
        return view(*args, **kwargs)
    return wrapped


def _report_error(message: str, err: Exception) -> None:
    """Ghi lỗi kỹ thuật vào log nhưng chỉ hiển thị thông báo an toàn."""
    current_app.logger.exception("%s: %s", message, err)


@circulation_bp.route("/")
@_login_required
def index():
    """Trang quản lý phiếu mượn và lịch sử mượn trả."""
    loans = []
    try:
        user = _current_user()
        reader_id = None
        if user["role"] not in STAFF_ROLES:
            reader = models.reader_for_user(user["id"])
            reader_id = reader["reader_id"] if reader else -1
        loans = models.list_loans(
            request.args.get("q", ""), request.args.get("status", ""), reader_id=reader_id
        )
    except Exception as err:
        _report_error("Không tải được danh sách phiếu mượn", err)
        flash("Chưa thể tải danh sách phiếu mượn. Vui lòng thử lại sau.", "danger")
    return render_template(
        "circulation/index.html", loans=loans,
        filters={"q": request.args.get("q", ""), "status": request.args.get("status", "")},
    )


@circulation_bp.route("/new", methods=["GET", "POST"])
@_staff_required
def new_loan():
    """Hiển thị và tiếp nhận biểu mẫu lập phiếu mượn tại quầy."""
    if request.method == "POST":
        try:
            reader_id = int(request.form.get("reader_id", ""))
            barcodes = request.form.getlist("barcodes")
            if not barcodes:
                barcodes = request.form.get("barcodes_text", "").splitlines()
            slip_id = services.issue_loan(reader_id, barcodes, _current_user()["id"])
            flash("Đã lập phiếu mượn thành công.", "success")
            return redirect(url_for("circulation.loan_detail", slip_id=slip_id))
        except (ValueError, TypeError):
            flash("Mã bạn đọc không hợp lệ.", "warning")
        except ServiceError as err:
            flash(str(err), "warning")
        except Exception as err:
            _report_error("Không thể lập phiếu mượn", err)
            flash("Không thể lập phiếu mượn lúc này. Dữ liệu chưa được lưu.", "danger")
    return render_template("circulation/new_loan.html")


@circulation_bp.route("/loans/<int:slip_id>")
@_login_required
def loan_detail(slip_id: int):
    """Hiển thị chi tiết một phiếu mượn."""
    try:
        loan = models.get_loan(slip_id)
    except Exception as err:
        _report_error("Không thể tải chi tiết phiếu mượn", err)
        flash("Chưa thể tải phiếu mượn. Vui lòng thử lại sau.", "danger")
        return redirect(url_for("circulation.index"))
    if not loan:
        abort(404)
    user = _current_user()
    if user.get("role") not in STAFF_ROLES:
        try:
            reader = models.reader_for_user(user["id"])
        except Exception as err:
            _report_error("Không kiểm tra được quyền xem phiếu mượn", err)
            flash("Không thể kiểm tra quyền truy cập phiếu mượn.", "danger")
            return redirect(url_for("circulation.index"))
        if not reader or reader["reader_id"] != loan["reader_id"]:
            abort(403)
    return render_template("circulation/loan_detail.html", loan=loan, is_staff=bool(
        _current_user() and _current_user().get("role") in STAFF_ROLES
    ))


@circulation_bp.route("/return", methods=["GET"])
@_staff_required
def return_page():
    """Trang tìm phiếu và xử lý trả sách."""
    try:
        loans = [
            models.get_loan(loan["id"])
            for loan in models.list_loans(request.args.get("q", ""), "active")
        ]
        loans = [loan for loan in loans if loan]
    except Exception as err:
        _report_error("Không thể tải dữ liệu trả sách", err)
        loans = []
        flash("Chưa thể tải danh sách sách đang mượn.", "danger")
    return render_template("circulation/return.html", loans=loans, query=request.args.get("q", ""))


@circulation_bp.route("/details/<int:detail_id>/return", methods=["POST"])
@_staff_required
def return_book(detail_id: int):
    """Ghi nhận trả sách và thông báo tiền phạt nếu có."""
    try:
        result = services.return_book(detail_id)
        if result["fine_amount"]:
            flash(f"Đã nhận sách. Tiền phạt quá hạn: {result['fine_amount']:,} đồng.", "warning")
        else:
            flash("Đã nhận sách đúng hạn, không phát sinh tiền phạt.", "success")
    except ServiceError as err:
        flash(str(err), "warning")
    except Exception as err:
        _report_error("Không thể ghi nhận trả sách", err)
        flash("Không thể ghi nhận trả sách lúc này.", "danger")
    return redirect(url_for("circulation.return_page"))


@circulation_bp.route("/details/<int:detail_id>/renew", methods=["POST"])
@_login_required
def renew_book(detail_id: int):
    """Gia hạn sách theo yêu cầu bạn đọc hoặc thủ thư."""
    user = _current_user()
    detail = None
    try:
        detail = models.get_detail(detail_id)
        is_staff = user.get("role") in STAFF_ROLES
        if not detail:
            abort(404)
        if not is_staff:
            reader = models.reader_for_user(user["id"])
            if not reader or reader["reader_id"] != detail["reader_id"]:
                abort(403)
        new_due = services.renew_book(detail_id)
        flash(f"Đã gia hạn đến ngày {new_due.strftime('%d/%m/%Y')}.", "success")
    except HTTPException:
        raise
    except ServiceError as err:
        flash(str(err), "warning")
    except Exception as err:
        _report_error("Không thể gia hạn sách", err)
        flash("Không thể gia hạn lúc này.", "danger")
    return redirect(url_for("circulation.loan_detail", slip_id=detail["slip_id"])
                    if detail else url_for("circulation.index"))


@circulation_bp.route("/reservations", methods=["GET"])
def reservations():
    """Trang quản lý hàng đợi giữ chỗ của thư viện hoặc độc giả hiện tại."""
    user = _current_user()
    if not user:
        return redirect(url_for("auth.login", next=request.full_path))
    reader_id = None
    if user and user.get("role") not in STAFF_ROLES:
        try:
            reader = models.reader_for_user(user["id"])
            reader_id = reader["reader_id"] if reader else -1
        except Exception as err:
            _report_error("Không thể tra cứu bạn đọc", err)
            flash("Không thể tải thông tin giữ chỗ.", "danger")
            return render_template("circulation/reservations.html", reservations=[], is_staff=False)
    try:
        rows = models.list_reservations(reader_id, request.args.get("status", ""))
    except Exception as err:
        _report_error("Không thể tải danh sách giữ chỗ", err)
        rows = []
        flash("Chưa thể tải danh sách giữ chỗ.", "danger")
    return render_template(
        "circulation/reservations.html", reservations=rows,
        is_staff=bool(user and user.get("role") in STAFF_ROLES),
        status_filter=request.args.get("status", ""),
    )


@circulation_bp.route("/reservations/new", methods=["POST"])
@_login_required
def create_reservation():
    """Đăng ký giữ chỗ online cho bản thân hoặc độc giả được thủ thư chọn."""
    user = _current_user()
    try:
        title_id = int(request.form.get("title_id", ""))
        if user.get("role") in STAFF_ROLES and request.form.get("reader_id"):
            reader_id = int(request.form["reader_id"])
        else:
            reader = models.reader_for_user(user["id"])
            if not reader:
                raise ServiceError("Tài khoản này chưa được liên kết với thẻ bạn đọc.")
            reader_id = reader["reader_id"]
        services.reserve_title(reader_id, title_id)
        flash("Đã đăng ký giữ chỗ. Bạn có thể theo dõi trạng thái tại trang Giữ chỗ.", "success")
    except (ValueError, TypeError):
        flash("Mã đầu sách hoặc bạn đọc không hợp lệ.", "warning")
    except ServiceError as err:
        flash(str(err), "warning")
    except Exception as err:
        _report_error("Không thể tạo yêu cầu giữ chỗ", err)
        flash("Không thể đăng ký giữ chỗ lúc này.", "danger")
    try:
        title_id = int(request.form.get("title_id", ""))
    except ValueError:
        return redirect(url_for("circulation.reservations"))
    return redirect(url_for("books.detail", title_id=title_id))


@circulation_bp.route("/reservations/<int:reservation_id>/cancel", methods=["POST"])
@_login_required
def cancel_reservation(reservation_id: int):
    """Hủy yêu cầu giữ chỗ của độc giả hoặc thủ thư."""
    user = _current_user()
    try:
        reader_id = None
        if user.get("role") not in STAFF_ROLES:
            reader = models.reader_for_user(user["id"])
            reader_id = reader["reader_id"] if reader else -1
        services.cancel_hold(reservation_id, reader_id)
        flash("Đã hủy yêu cầu giữ chỗ.", "success")
    except ServiceError as err:
        flash(str(err), "warning")
    except Exception as err:
        _report_error("Không thể hủy giữ chỗ", err)
        flash("Không thể hủy giữ chỗ lúc này.", "danger")
    return redirect(url_for("circulation.reservations"))


@circulation_bp.route("/api/readers")
@_staff_required
def api_readers():
    """API AJAX tìm nhanh bạn đọc theo mã, tên hoặc số thẻ."""
    keyword = request.args.get("q", "").strip()
    if len(keyword) < 2:
        return jsonify([])
    try:
        return jsonify(models.search_readers(keyword))
    except Exception as err:
        _report_error("API tìm bạn đọc gặp lỗi", err)
        return jsonify({"error": "Không thể tìm bạn đọc lúc này."}), 503


@circulation_bp.route("/api/copies/<path:barcode>")
@_staff_required
def api_copy(barcode: str):
    """API tra cứu nhanh đầu sách theo mã vạch."""
    try:
        copy = models.get_copy_by_barcode(barcode)
        if not copy:
            return jsonify({"error": "Không tìm thấy mã sách."}), 404
        return jsonify(copy)
    except Exception as err:
        _report_error("API tra cứu sách gặp lỗi", err)
        return jsonify({"error": "Không thể tra cứu sách lúc này."}), 503


@circulation_bp.route("/api/readers/<int:reader_id>/limit")
@_staff_required
def api_reader_limit(reader_id: int):
    """API AJAX kiểm tra hạn mức ngay khi chọn độc giả."""
    try:
        result = services.check_eligibility(reader_id)
        return jsonify(result)
    except ServiceError as err:
        return jsonify({"allowed": False, "message": str(err)}), 400
    except Exception as err:
        _report_error("API kiểm tra hạn mức gặp lỗi", err)
        return jsonify({"error": "Không thể kiểm tra hạn mức lúc này."}), 503
