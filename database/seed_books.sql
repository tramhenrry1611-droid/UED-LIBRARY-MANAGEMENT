SET NAMES utf8mb4;
-- [TV2 - Hoài Linh] Dữ liệu mẫu cho module books (5 đầu sách giáo trình UED).

INSERT INTO faculties (code, name) VALUES
 ('TOAN','Khoa Toán học'), ('LY','Khoa Vật lý'), ('HOA','Khoa Hóa học'),
 ('SINH','Khoa Sinh - Môi trường'), ('TIN','Khoa Công nghệ Thông tin'),
 ('VAN','Khoa Ngữ văn'), ('SU','Khoa Lịch sử'), ('DIA','Khoa Địa lý'),
 ('TLGD','Khoa Tâm lý - Giáo dục'), ('GDTH','Khoa Giáo dục Tiểu học');

INSERT INTO categories (name, description) VALUES
 ('Giáo trình','Tài liệu chính thức của học phần'),
 ('Sách tham khảo','Tài liệu bổ trợ môn học'),
 ('Nghiệp vụ sư phạm','Phương pháp và kỹ năng giảng dạy'),
 ('Văn học','Tác phẩm và nghiên cứu văn học'),
 ('Luận văn - Đề tài','Luận văn, khóa luận, đề tài NCKH');

INSERT INTO authors (name) VALUES
 ('Phạm Anh Phương'),
 ('Trần Văn Hưng'),
 ('Nguyễn Đình Lầu'),
 ('Quách Hải Thọ'),
 ('Nguyễn Trọng Phúc'),
 ('Lê Quang Sơn'),
 ('Nguyễn Thị Trâm Anh'),
 ('Lê Mỹ Dung'),
 ('Hồ Thị Thúy Hằng'),
 ('Phan Quang Như Anh'),
 ('Nguyễn Thị Hà Phương'),
 ('Nguyễn Thị Sinh'),
 ('Phan Đức Tuấn'),
 ('Ngô Thị Bích Thủy');

INSERT INTO book_titles (isbn, title, publisher, publish_year, edition, pages, is_textbook, category_id, faculty_id) VALUES
 ('9786044796574','Giáo trình Cấu trúc dữ liệu và giải thuật','NXB Đại học Quốc gia TP. Hồ Chí Minh',2024,'Xuất bản lần thứ 1',175,1,1,5),
 ('8935279132546','Giáo trình Lịch sử Đảng Cộng sản Việt Nam','NXB Chính trị quốc gia Sự thật',2021,NULL,440,1,1,7),
 (NULL,'Giáo trình Tâm lý học giáo dục','NXB Đà Nẵng',2019,NULL,NULL,1,1,9),
 (NULL,'Giáo trình Giải tích thực và Đại số tuyến tính','Trường Đại học Sư phạm - Đại học Đà Nẵng',2017,'Lưu hành nội bộ',NULL,1,1,1),
 (NULL,'Giáo trình Toán rời rạc','NXB Đại học Quốc gia TP. Hồ Chí Minh',2023,NULL,206,1,1,5);

INSERT INTO book_authors (title_id, author_id) VALUES
 (1,1),(1,2),(1,3),(1,4),
 (2,5),
 (3,6),(3,7),(3,8),(3,9),
 (4,10),(4,11),(4,12),(4,13),(4,14),
 (5,3),(5,1),(5,2);

INSERT INTO book_copies (title_id, barcode, status, location, price, acquired_date) VALUES
 (1,'UED00001001','available','Kho CNTT - Kệ B1',70000,'2024-09-01'),
 (1,'UED00001002','available','Kho CNTT - Kệ B1',70000,'2024-09-01'),
 (2,'UED00002001','available','Kho Lịch sử - Kệ D1',75000,'2024-09-01'),
 (2,'UED00002002','available','Kho Lịch sử - Kệ D1',75000,'2024-09-01'),
 (3,'UED00003001','available','Kho Tâm lý - Kệ C1',80000,'2024-09-15'),
 (3,'UED00003002','available','Kho Tâm lý - Kệ C1',80000,'2024-09-15'),
 (4,'UED00004001','available','Kho Toán - Kệ A1',NULL,'2024-09-01'),
 (4,'UED00004002','available','Kho Toán - Kệ A1',NULL,'2024-09-01'),
 (4,'UED00004003','available','Kho Toán - Kệ A1',NULL,'2024-09-01'),
 (5,'UED00005001','available','Kho CNTT - Kệ B2',NULL,'2024-09-01'),
 (5,'UED00005002','available','Kho CNTT - Kệ B2',NULL,'2024-09-01');
