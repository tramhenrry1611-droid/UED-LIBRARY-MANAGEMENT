-- Bổ sung schema lưu thông; chạy sau schema users/readers và books_schema.sql.
-- Chỉ tạo bảng mới, không sửa/xóa dữ liệu hay cấu trúc bảng hiện hữu.
CREATE TABLE IF NOT EXISTS borrow_slips (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    reader_id   INT NOT NULL,
    issued_by   INT NULL,
    borrowed_at DATE NOT NULL,
    due_date    DATE NOT NULL,
    status      ENUM('active', 'returned') NOT NULL DEFAULT 'active',
    created_at  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_borrow_slips_reader (reader_id),
    INDEX idx_borrow_slips_status_due (status, due_date),
    CONSTRAINT fk_borrow_slips_reader FOREIGN KEY (reader_id)
        REFERENCES readers(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS borrow_details (
    id              INT AUTO_INCREMENT PRIMARY KEY,
    borrow_slip_id  INT NOT NULL,
    copy_id         INT NOT NULL,
    due_date        DATE NOT NULL,
    returned_at     DATE NULL,
    renewal_count   TINYINT UNSIGNED NOT NULL DEFAULT 0,
    fine_amount     DECIMAL(12, 0) NOT NULL DEFAULT 0,
    created_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_borrow_details_slip (borrow_slip_id),
    CONSTRAINT fk_borrow_details_slip FOREIGN KEY (borrow_slip_id)
        REFERENCES borrow_slips(id) ON DELETE CASCADE,
    CONSTRAINT fk_borrow_details_copy FOREIGN KEY (copy_id)
        REFERENCES book_copies(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS reservations (
    id                INT AUTO_INCREMENT PRIMARY KEY,
    reader_id         INT NOT NULL,
    title_id          INT NOT NULL,
    reserved_copy_id  INT NULL,
    status            ENUM('waiting', 'ready', 'fulfilled', 'cancelled')
                      NOT NULL DEFAULT 'waiting',
    created_at        DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_reservations_queue (title_id, status, created_at, id),
    INDEX idx_reservations_reader (reader_id, status),
    INDEX idx_reservations_copy (reserved_copy_id),
    CONSTRAINT fk_reservations_reader FOREIGN KEY (reader_id)
        REFERENCES readers(id),
    CONSTRAINT fk_reservations_title FOREIGN KEY (title_id)
        REFERENCES book_titles(id) ON DELETE CASCADE,
    CONSTRAINT fk_reservations_copy FOREIGN KEY (reserved_copy_id)
        REFERENCES book_copies(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
