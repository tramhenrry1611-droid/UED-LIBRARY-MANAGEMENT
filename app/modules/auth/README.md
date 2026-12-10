# Mô-đun Auth — Tài khoản, Phân quyền & Bạn đọc UED

- **Thành viên phụ trách:** Thành viên 1 (Nhóm trưởng)
- **Nhánh Git:** `feat/nhomtruong-auth`
- **Phạm vi:** Đăng nhập/đăng xuất, decorator phân quyền dùng chung (`decorators.py`), hồ sơ bạn đọc & quản lý thẻ thư viện UED.

## Hướng dẫn dùng bộ phân quyền cho 4 thành viên còn lại
```python
from app.modules.auth.decorators import login_required, role_required

@books_bp.route("/manage")
@role_required("admin", "librarian")
def manage():
    ...
```
