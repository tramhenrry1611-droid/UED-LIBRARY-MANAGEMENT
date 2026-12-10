-- Cơ sở dữ liệu Hệ thống Quản lý Thư viện - ĐH Sư phạm - ĐH Đà Nẵng (UED)
-- Tương thích MySQL 8.x và TiDB Cloud

CREATE TABLE IF NOT EXISTS faculties (
    id INT AUTO_INCREMENT PRIMARY KEY,
    code VARCHAR(20) NOT NULL UNIQUE,
    name VARCHAR(150) NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- [TV1 - Auth] Tài khoản & Phân quyền
CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(50) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    full_name VARCHAR(120) NOT NULL,
    email VARCHAR(120) UNIQUE,
    role ENUM('admin', 'librarian', 'lecturer', 'student') NOT NULL DEFAULT 'student',
    is_active TINYINT(1) NOT NULL DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- [TV1 - Auth] Hồ sơ Bạn đọc UED (Sinh viên / Giảng viên)
CREATE TABLE IF NOT EXISTS readers (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL UNIQUE,
    reader_code VARCHAR(30) NOT NULL UNIQUE,
    reader_type ENUM('student', 'lecturer') NOT NULL DEFAULT 'student',
    faculty_id INT NULL,
    class_name VARCHAR(60) NULL,
    phone VARCHAR(20) NULL,
    address VARCHAR(255) NULL,
    CONSTRAINT fk_readers_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    CONSTRAINT fk_readers_faculty FOREIGN KEY (faculty_id) REFERENCES faculties(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- [TV1 - Auth] Thẻ thư viện
CREATE TABLE IF NOT EXISTS library_cards (
    id INT AUTO_INCREMENT PRIMARY KEY,
    reader_id INT NOT NULL UNIQUE,
    card_number VARCHAR(30) NOT NULL UNIQUE,
    issued_date DATE NOT NULL,
    expiry_date DATE NOT NULL,
    status ENUM('active', 'locked', 'expired') NOT NULL DEFAULT 'active',
    CONSTRAINT fk_cards_reader FOREIGN KEY (reader_id) REFERENCES readers(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- [TV2 - Books] Thể loại sách
CREATE TABLE IF NOT EXISTS categories (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(120) NOT NULL UNIQUE,
    description VARCHAR(255) NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- [TV2 - Books] Đầu sách / Giáo trình
CREATE TABLE IF NOT EXISTS books (
    id INT AUTO_INCREMENT PRIMARY KEY,
    isbn VARCHAR(30) UNIQUE,
    title VARCHAR(255) NOT NULL,
    author VARCHAR(150) NOT NULL,
    publisher VARCHAR(150) NULL,
    publish_year INT NULL,
    category_id INT NULL,
    faculty_id INT NULL,
    total_copies INT NOT NULL DEFAULT 0,
    available_copies INT NOT NULL DEFAULT 0,
    shelf_location VARCHAR(60) NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_books_category FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE SET NULL,
    CONSTRAINT fk_books_faculty FOREIGN KEY (faculty_id) REFERENCES faculties(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- [TV2 - Books] Bản sao sách (mã cá biệt / mã vạch)
CREATE TABLE IF NOT EXISTS book_copies (
    id INT AUTO_INCREMENT PRIMARY KEY,
    book_id INT NOT NULL,
    barcode VARCHAR(40) NOT NULL UNIQUE,
    condition_status ENUM('new', 'good', 'damaged', 'lost') NOT NULL DEFAULT 'good',
    status ENUM('available', 'borrowed', 'reserved', 'lost') NOT NULL DEFAULT 'available',
    CONSTRAINT fk_copies_book FOREIGN KEY (book_id) REFERENCES books(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- [TV3 - Circulation] Phiếu mượn
CREATE TABLE IF NOT EXISTS borrow_slips (
    id INT AUTO_INCREMENT PRIMARY KEY,
    reader_id INT NOT NULL,
    librarian_id INT NULL,
    borrow_date DATE NOT NULL,
    due_date DATE NOT NULL,
    return_date DATE NULL,
    status ENUM('borrowing', 'returned', 'overdue') NOT NULL DEFAULT 'borrowing',
    note VARCHAR(255) NULL,
    CONSTRAINT fk_slips_reader FOREIGN KEY (reader_id) REFERENCES readers(id) ON DELETE CASCADE,
    CONSTRAINT fk_slips_librarian FOREIGN KEY (librarian_id) REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- [TV3 - Circulation] Chi tiết sách trong phiếu mượn
CREATE TABLE IF NOT EXISTS borrow_details (
    id INT AUTO_INCREMENT PRIMARY KEY,
    slip_id INT NOT NULL,
    copy_id INT NOT NULL,
    return_date DATE NULL,
    CONSTRAINT fk_details_slip FOREIGN KEY (slip_id) REFERENCES borrow_slips(id) ON DELETE CASCADE,
    CONSTRAINT fk_details_copy FOREIGN KEY (copy_id) REFERENCES book_copies(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- [TV3 - Circulation] Đặt giữ chỗ sách online
CREATE TABLE IF NOT EXISTS reservations (
    id INT AUTO_INCREMENT PRIMARY KEY,
    reader_id INT NOT NULL,
    book_id INT NOT NULL,
    reserved_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    expires_at DATETIME NULL,
    status ENUM('pending', 'fulfilled', 'cancelled', 'expired') NOT NULL DEFAULT 'pending',
    CONSTRAINT fk_res_reader FOREIGN KEY (reader_id) REFERENCES readers(id) ON DELETE CASCADE,
    CONSTRAINT fk_res_book FOREIGN KEY (book_id) REFERENCES books(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- [TV4 - Penalties] Phiếu phạt quá hạn / hư mất
CREATE TABLE IF NOT EXISTS penalties (
    id INT AUTO_INCREMENT PRIMARY KEY,
    slip_id INT NOT NULL,
    reader_id INT NOT NULL,
    reason VARCHAR(255) NOT NULL,
    amount DECIMAL(10, 0) NOT NULL DEFAULT 0,
    paid_status ENUM('unpaid', 'paid') NOT NULL DEFAULT 'unpaid',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    paid_at DATETIME NULL,
    CONSTRAINT fk_penalties_slip FOREIGN KEY (slip_id) REFERENCES borrow_slips(id) ON DELETE CASCADE,
    CONSTRAINT fk_penalties_reader FOREIGN KEY (reader_id) REFERENCES readers(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- [TV4 - Penalties] Thông báo tới bạn đọc
CREATE TABLE IF NOT EXISTS notifications (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    title VARCHAR(180) NOT NULL,
    message TEXT NOT NULL,
    is_read TINYINT(1) NOT NULL DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_notif_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
