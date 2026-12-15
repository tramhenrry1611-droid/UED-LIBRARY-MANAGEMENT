SET NAMES utf8mb4;
-- [TV2 - Hoài Linh] Các bảng của module books. Gộp vào database/schema.sql của nhóm.
-- Thứ tự tạo bảng: faculties, categories, authors -> book_titles -> book_authors, book_copies

CREATE TABLE IF NOT EXISTS faculties (
    id    INT AUTO_INCREMENT PRIMARY KEY,
    code  VARCHAR(20)  NOT NULL UNIQUE,
    name  VARCHAR(150) NOT NULL UNIQUE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS categories (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    name        VARCHAR(150) NOT NULL UNIQUE,
    description VARCHAR(255)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS authors (
    id   INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(150) NOT NULL UNIQUE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS book_titles (
    id           INT AUTO_INCREMENT PRIMARY KEY,
    isbn         VARCHAR(20) UNIQUE,
    title        VARCHAR(255) NOT NULL,
    publisher    VARCHAR(150),
    publish_year INT,
    edition      VARCHAR(50),
    pages        INT,
    language     VARCHAR(50) DEFAULT 'Tiếng Việt',
    description  TEXT,
    is_textbook  TINYINT(1) NOT NULL DEFAULT 0,
    category_id  INT NULL,
    faculty_id   INT NULL,
    created_at   DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at   DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_titles_title (title),
    CONSTRAINT fk_titles_category FOREIGN KEY (category_id) REFERENCES categories(id),
    CONSTRAINT fk_titles_faculty  FOREIGN KEY (faculty_id)  REFERENCES faculties(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS book_authors (
    title_id  INT NOT NULL,
    author_id INT NOT NULL,
    PRIMARY KEY (title_id, author_id),
    CONSTRAINT fk_ba_title  FOREIGN KEY (title_id)  REFERENCES book_titles(id) ON DELETE CASCADE,
    CONSTRAINT fk_ba_author FOREIGN KEY (author_id) REFERENCES authors(id)     ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS book_copies (
    id            INT AUTO_INCREMENT PRIMARY KEY,
    title_id      INT NOT NULL,
    barcode       VARCHAR(30) NOT NULL UNIQUE,
    status        ENUM('available','borrowed','reserved','lost','damaged','maintenance')
                  NOT NULL DEFAULT 'available',
    location      VARCHAR(100),
    price         DECIMAL(12,0) DEFAULT 0,
    acquired_date DATE,
    note          VARCHAR(255),
    created_at    DATETIME DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_copies_status (status),
    CONSTRAINT fk_copies_title FOREIGN KEY (title_id) REFERENCES book_titles(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
