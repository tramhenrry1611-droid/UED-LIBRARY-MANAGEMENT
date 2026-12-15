"""Kiểm thử mô-đun books (TV2 - Hoài Linh). Chạy: pytest tests/test_books.py -v"""
import pytest

from app.modules.books import models, services
from app.modules.books.models import CopyStatus
from app.modules.books.services import ServiceError


@pytest.fixture()
def sample(app):
    faculty_id = services.save_catalog_item("faculty", "Khoa Toán học", code="toan")
    category_id = services.save_catalog_item("category", "Giáo trình")
    title_id = services.create_title(
        {"title": "Giải tích 1", "isbn": "978-604-0000-01-1", "publish_year": "2021",
         "is_textbook": "on", "faculty_id": faculty_id, "category_id": category_id},
        "Nguyễn Văn An; Trần Thị Bình")
    return services.get_title(title_id)


def test_create_title_normalizes_isbn_and_authors(sample):
    assert sample["isbn"] == "9786040000011"
    assert sample["author_names"] == "Nguyễn Văn An, Trần Thị Bình"
    assert sample["is_textbook"] == 1
    assert sample["faculty_name"] == "Khoa Toán học"


@pytest.mark.parametrize("data,msg", [
    ({"title": ""}, "Nhan đề"),
    ({"title": "A", "isbn": "123"}, "ISBN"),
    ({"title": "A", "publish_year": "abc"}, "Năm xuất bản"),
    ({"title": "A", "publish_year": "3000"}, "Năm xuất bản"),
    ({"title": "A", "faculty_id": "999"}, "Khoa không tồn tại"),
])
def test_create_title_validation(app, data, msg):
    with pytest.raises(ServiceError, match=msg):
        services.create_title(data)


def test_duplicate_isbn_rejected(sample):
    with pytest.raises(ServiceError, match="đã tồn tại"):
        services.create_title({"title": "Sách khác", "isbn": "9786040000011"})


def test_update_title_changes_authors(sample):
    services.update_title(sample["id"], {"title": "Giải tích 1 (mới)"}, "Phạm Minh Dũng")
    updated = services.get_title(sample["id"])
    assert updated["title"] == "Giải tích 1 (mới)"
    assert updated["author_names"] == "Phạm Minh Dũng"
    assert updated["isbn"] is None


def test_add_copies_generates_unique_sequential_barcodes(sample):
    codes = services.add_copies(sample["id"], 3, "Kho Toán - A1", 85000)
    assert codes == [f"UED{sample['id']:05d}00{i}" for i in (1, 2, 3)]
    assert services.add_copies(sample["id"], 2)[0].endswith("004")
    title = services.get_title(sample["id"])
    assert title["total_copies"] == 5 and title["available_copies"] == 5


def test_search_filters(sample):
    other_id = services.create_title({"title": "Lập trình Python"}, "Lê Hoàng Cường")
    services.add_copies(other_id, 1)
    assert services.search_titles(q="giải tích").total == 1
    assert services.search_titles(q="GIẢI TÍCH").total == 1               # không phân biệt hoa thường
    assert services.search_titles(q="Hoàng Cường").total == 1             # tìm theo tác giả
    assert services.search_titles(q="9786040000011").total == 1           # tìm theo ISBN
    assert services.search_titles(textbook_only=True).total == 1
    assert services.search_titles(only_available=True).total == 1         # sample chưa có bản sao
    assert services.search_titles(faculty_id=sample["faculty_id"]).total == 1
    assert services.search_titles(q="100%").total == 0                    # ký tự % không phải ký tự đại diện


def test_search_pagination(app):
    for i in range(5):
        services.create_title({"title": f"Sách số {i}"})
    page2 = services.search_titles(page=2, per_page=2)
    assert page2.total == 5 and page2.pages == 3 and len(page2.items) == 2


def test_sql_injection_attempt_is_harmless(sample):
    assert services.search_titles(q="' OR 1=1 -- ").total == 0
    assert services.search_titles(q="x'; DROP TABLE book_titles; --").total == 0
    assert services.search_titles().total == 1


def test_cannot_delete_borrowed_copy_or_title(sample):
    services.add_copies(sample["id"], 1)
    copy_id = services.get_title(sample["id"])["copies"][0]["id"]
    services.set_copy_status(copy_id, CopyStatus.BORROWED)           # TV3 đánh dấu đang mượn
    with pytest.raises(ServiceError, match="đang mượn"):
        services.delete_copy(copy_id)
    with pytest.raises(ServiceError, match="đang mượn"):
        services.delete_title(sample["id"])
    with pytest.raises(ServiceError):
        services.change_copy_status_manual(copy_id, CopyStatus.DAMAGED)
    services.set_copy_status(copy_id, CopyStatus.AVAILABLE)          # TV3 ghi nhận trả sách
    services.delete_title(sample["id"])
    assert models.summary()["total_copies"] == 0                     # bản sao xóa theo (CASCADE)


def test_manual_status_rules(sample):
    services.add_copies(sample["id"], 1)
    copy_id = services.get_title(sample["id"])["copies"][0]["id"]
    services.change_copy_status_manual(copy_id, CopyStatus.MAINTENANCE)
    assert services.count_available(sample["id"]) == 0
    with pytest.raises(ServiceError):
        services.change_copy_status_manual(copy_id, CopyStatus.BORROWED)   # không được đặt tay
    with pytest.raises(ServiceError):
        services.set_copy_status(copy_id, "khong-hop-le")


def test_update_copy_keeps_price_when_blank(sample):
    services.add_copies(sample["id"], 1, "Kho A", 85000)
    copy_id = services.get_title(sample["id"])["copies"][0]["id"]
    services.update_copy(copy_id, "Kho B", "", "ghi chú")
    copy = services.get_copy(copy_id)
    assert copy["location"] == "Kho B" and int(copy["price"]) == 85000


def test_catalog_rules(sample):
    with pytest.raises(ServiceError, match="Không thể xóa"):
        services.delete_catalog_item("faculty", sample["faculty_id"])
    with pytest.raises(ServiceError, match="đã tồn tại"):
        services.save_catalog_item("category", "giáo trình")           # trùng tên, không phân biệt hoa thường
    with pytest.raises(ServiceError, match="Mã khoa"):
        services.save_catalog_item("faculty", "Khoa khác", code="TOAN")
    free_id = services.save_catalog_item("category", "Tham khảo")
    services.delete_catalog_item("category", free_id)


def test_lookup_by_barcode_and_summary(sample):
    codes = services.add_copies(sample["id"], 2)
    copy = services.get_copy_by_barcode(codes[0])
    assert copy["title"] == "Giải tích 1" and copy["status_label"] == "Sẵn sàng"
    assert services.get_copy_by_barcode("KHONGCO") is None
    summary = services.catalog_summary()
    assert summary["total_titles"] == 1 and summary["total_copies"] == 2
    assert summary["by_status"]["available"] == 2
    assert summary["copies_by_faculty"] == [{"faculty": "Khoa Toán học", "copies": 2}]


# ---- Routes ----
def test_public_pages_and_api(client, sample):
    assert client.get("/books/?q=giải").status_code == 200
    assert client.get(f"/books/{sample['id']}").status_code == 200
    assert client.get("/books/99999").status_code == 404
    code = services.add_copies(sample["id"], 1)[0]
    assert client.get(f"/books/api/copies/{code}").get_json()["title"] == "Giải tích 1"
    assert client.get("/books/api/copies/KHONGCO").status_code == 404
    assert client.get("/books/api/search?q=giải").get_json()[0]["title"] == "Giải tích 1"


def test_only_staff_can_modify(client, sample):
    with client.session_transaction() as sess:
        sess["role"] = "student"
    assert client.get("/books/new").status_code == 403
    assert client.post(f"/books/{sample['id']}/delete").status_code == 403
    with client.session_transaction() as sess:
        sess["role"] = "librarian"
    assert client.get("/books/new").status_code == 200
    r = client.post("/books/new", data={"title": "Sách mới", "authors": "Phạm Minh Dũng"})
    assert r.status_code == 302
    assert client.get("/books/catalog").status_code == 200
    assert client.get(f"/books/copies/1/barcode.svg").status_code in (200, 404, 501)


def test_student_page_hides_edit_buttons(client, sample):
    with client.session_transaction() as sess:
        sess["role"] = "student"
    assert "Sửa thông tin" not in client.get(f"/books/{sample['id']}").get_data(as_text=True)
    with client.session_transaction() as sess:
        sess["role"] = "admin"
    assert "Sửa thông tin" in client.get(f"/books/{sample['id']}").get_data(as_text=True)
