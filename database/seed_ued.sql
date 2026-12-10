-- Dữ liệu danh mục mẫu cho Thư viện ĐH Sư phạm - ĐH Đà Nẵng (13 Khoa)

INSERT IGNORE INTO faculties (code, name) VALUES
('TOAN', 'Khoa Toán'),
('TIN', 'Khoa Tin học'),
('VL', 'Khoa Vật lí'),
('HH', 'Khoa Hóa học'),
('SHMT', 'Khoa Sinh - Môi trường'),
('GDCT', 'Khoa Giáo dục Chính trị'),
('VAN', 'Khoa Ngữ văn'),
('LS', 'Khoa Lịch sử'),
('DL', 'Khoa Địa lí'),
('GDTH', 'Khoa Giáo dục Tiểu học'),
('GDMN', 'Khoa Giáo dục Mầm non'),
('TLGD', 'Khoa Tâm lý - Giáo dục'),
('GDTC', 'Khoa Giáo dục Thể chất');

INSERT IGNORE INTO categories (name, description) VALUES
('Giáo trình', 'Giáo trình chính thức các học phần chuyên ngành UED'),
('Giáo trình đại cương', 'Giáo trình các học phần chung và nghiệp vụ sư phạm'),
('Tài liệu tham khảo', 'Sách chuyên khảo, bài giảng và tài liệu nghiên cứu');

INSERT IGNORE INTO books (isbn, title, author, publisher, publish_year, category_id, faculty_id, total_copies, available_copies, shelf_location) VALUES
('GT001', 'Giáo trình Nhập môn Công nghệ Phần mềm', 'Nguyễn Văn A', 'NXB ĐH Sư phạm', 2023, 1, 2, 3, 3, 'Tầng 2 - Kệ A1-01'),
('GT002', 'Cơ sở dữ liệu MySQL và Ứng dụng Web', 'Trần Thị B', 'NXB Giáo dục Việt Nam', 2024, 1, 2, 2, 2, 'Tầng 2 - Kệ A1-02'),
('GT003', 'Tâm lý học Sư phạm Đại học', 'Lê Minh C', 'NXB ĐH Sư phạm', 2022, 1, 12, 4, 4, 'Tầng 2 - Kệ B2-05'),
('GT004', 'Giải tích hàm nhiều biến', 'Phạm Quốc D', 'NXB ĐH Quốc gia', 2021, 1, 1, 3, 3, 'Tầng 2 - Kệ C1-03');
