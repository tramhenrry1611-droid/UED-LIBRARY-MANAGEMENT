"""Lớp Controller cho mô-đun Books (TV2 - Hoài Linh).

Blueprint `books_bp` được app/__init__.py đăng ký với url_prefix="/books".
"""
from functools import wraps
from io import BytesIO

from flask import (Blueprint, Response, abort, flash, jsonify, redirect,
                   render_template, request, session, url_for)

from . import services
from .models import CopyStatus
from .services import ServiceError

books_bp = Blueprint("books", __name__)

# Phân quyền: dùng decorator của TV1 (auth) nếu đã có; nếu chưa thì dùng bản tạm đọc session["role"].
try:
    from app.modules.auth.services import role_required  # type: ignore
except ImportError:
    def role_required(*roles):
        def decorator(view):
            @wraps(view)
            def wrapper(*args, **kwargs):
                if session.get("role") not in roles:
                    abort(403)
                return view(*args, **kwargs)
            return wrapper
        return decorator

STAFF = ("admin", "librarian")  # Admin & Thủ thư được thêm/sửa/xóa


def _form_context():
    return {"categories": services.list_catalog("category"),
            "faculties": services.list_catalog("faculty")}


# ------------------------------ OPAC (tra cứu) ------------------------------
@books_bp.route("/")
def index():
    args = request.args
    result = services.search_titles(
        q=args.get("q"),
        category_id=args.get("category_id", type=int),
        faculty_id=args.get("faculty_id", type=int),
        author_id=args.get("author_id", type=int),
        textbook_only=args.get("textbook") == "1",
        only_available=args.get("available") == "1",
        page=args.get("page", 1, type=int),
    )
    query_args = {k: v for k, v in args.items() if k != "page" and v}  # giữ bộ lọc khi chuyển trang
    return render_template("books/list.html", pagination=result, filters=args,
                           query_args=query_args, **_form_context())


@books_bp.route("/<int:title_id>")
def detail(title_id):
    try:
        title = services.get_title(title_id)
    except ServiceError:
        abort(404)
    return render_template("books/detail.html", title=title, CopyStatus=CopyStatus)


# ------------------------------ CRUD đầu sách ------------------------------
@books_bp.route("/new", methods=["GET", "POST"])
@role_required(*STAFF)
def create():
    if request.method == "POST":
        try:
            title_id = services.create_title(request.form, request.form.get("authors", ""))
            flash("Đã thêm đầu sách. Hãy thêm bản sao để bạn đọc có thể mượn.", "success")
            return redirect(url_for("books.detail", title_id=title_id))
        except ServiceError as err:
            flash(str(err), "danger")
    return render_template("books/title_form.html", title=None, form=request.form, **_form_context())


@books_bp.route("/<int:title_id>/edit", methods=["GET", "POST"])
@role_required(*STAFF)
def edit(title_id):
    try:
        title = services.get_title(title_id)
    except ServiceError:
        abort(404)
    if request.method == "POST":
        try:
            services.update_title(title_id, request.form, request.form.get("authors", ""))
            flash("Đã lưu thay đổi.", "success")
            return redirect(url_for("books.detail", title_id=title_id))
        except ServiceError as err:
            flash(str(err), "danger")
    return render_template("books/title_form.html", title=title, form=request.form, **_form_context())


@books_bp.route("/<int:title_id>/delete", methods=["POST"])
@role_required(*STAFF)
def delete(title_id):
    try:
        services.delete_title(title_id)
        flash("Đã xóa đầu sách.", "success")
        return redirect(url_for("books.index"))
    except ServiceError as err:
        flash(str(err), "danger")
        return redirect(url_for("books.detail", title_id=title_id))


# ------------------------------ Bản sao ------------------------------
@books_bp.route("/<int:title_id>/copies", methods=["POST"])
@role_required(*STAFF)
def add_copies(title_id):
    f = request.form
    try:
        barcodes = services.add_copies(title_id, f.get("quantity", 1), f.get("location"),
                                       f.get("price"), f.get("acquired_date"), f.get("note"))
        flash(f"Đã thêm {len(barcodes)} bản sao ({barcodes[0]} … {barcodes[-1]}).", "success")
    except ServiceError as err:
        flash(str(err), "danger")
    return redirect(url_for("books.detail", title_id=title_id))


@books_bp.route("/copies/<int:copy_id>/update", methods=["POST"])
@role_required(*STAFF)
def update_copy(copy_id):
    f = request.form
    try:
        copy = services.get_copy(copy_id)
    except ServiceError:
        abort(404)
    try:
        services.update_copy(copy_id, f.get("location"), f.get("price"), f.get("note"))
        if f.get("status") and f["status"] != copy["status"]:
            services.change_copy_status_manual(copy_id, f["status"])
        flash("Đã cập nhật bản sao.", "success")
    except ServiceError as err:
        flash(str(err), "danger")
    return redirect(url_for("books.detail", title_id=copy["title_id"]))


@books_bp.route("/copies/<int:copy_id>/delete", methods=["POST"])
@role_required(*STAFF)
def delete_copy(copy_id):
    try:
        copy = services.get_copy(copy_id)
    except ServiceError:
        abort(404)
    try:
        services.delete_copy(copy_id)
        flash("Đã xóa bản sao.", "success")
    except ServiceError as err:
        flash(str(err), "danger")
    return redirect(url_for("books.detail", title_id=copy["title_id"]))


@books_bp.route("/copies/<int:copy_id>/barcode.svg")
@role_required(*STAFF)
def barcode_label(copy_id):
    """Ảnh mã vạch Code128 (SVG) để in dán lên sách. Cần: pip install python-barcode."""
    try:
        copy = services.get_copy(copy_id)
    except ServiceError:
        abort(404)
    try:
        import barcode
        from barcode.writer import SVGWriter
    except ImportError:
        return Response("Chưa cài thư viện python-barcode.", status=501)
    buffer = BytesIO()
    barcode.get("code128", copy["barcode"], writer=SVGWriter()).write(buffer)
    return Response(buffer.getvalue(), mimetype="image/svg+xml")


# ------------------------------ Danh mục ------------------------------
@books_bp.route("/catalog")
@role_required(*STAFF)
def catalog():
    return render_template("books/catalog.html", categories=services.list_catalog("category"),
                           authors=services.list_catalog("author"),
                           faculties=services.list_catalog("faculty"))


@books_bp.route("/catalog/<kind>/save", methods=["POST"])
@role_required(*STAFF)
def catalog_save(kind):
    if kind not in ("category", "author", "faculty"):
        abort(404)
    f = request.form
    try:
        services.save_catalog_item(kind, f.get("name"), f.get("id", type=int),
                                   f.get("code"), f.get("description"))
        flash("Đã lưu danh mục.", "success")
    except ServiceError as err:
        flash(str(err), "danger")
    return redirect(url_for("books.catalog"))


@books_bp.route("/catalog/<kind>/<int:item_id>/delete", methods=["POST"])
@role_required(*STAFF)
def catalog_delete(kind, item_id):
    if kind not in ("category", "author", "faculty"):
        abort(404)
    try:
        services.delete_catalog_item(kind, item_id)
        flash("Đã xóa khỏi danh mục.", "success")
    except ServiceError as err:
        flash(str(err), "danger")
    return redirect(url_for("books.catalog"))


# ------------------------------ JSON API (cho TV3 quét mã vạch) ------------------------------
@books_bp.route("/api/copies/<barcode>")
def api_copy(barcode):
    copy = services.get_copy_by_barcode(barcode)
    if not copy:
        return jsonify({"error": "Không tìm thấy mã vạch."}), 404
    return jsonify({k: (int(v) if k == "price" and v is not None else v)
                    for k, v in copy.items() if k not in ("created_at", "acquired_date")})


@books_bp.route("/api/search")
def api_search():
    result = services.search_titles(q=request.args.get("q"), per_page=10)
    return jsonify([{"id": t["id"], "title": t["title"], "authors": t["author_names"],
                     "available_copies": t["available_copies"], "total_copies": t["total_copies"]}
                    for t in result.items])
