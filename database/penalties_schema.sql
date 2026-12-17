SET NAMES utf8mb4;
-- [TV4 - Ngân] Bảng phạt & thông báo. Chạy SAU schema.sql, books_schema.sql và circulation_schema.sql
-- (cần các bảng readers, book_copies, borrow_slips, borrow_details).
--
-- penalties.borrow_detail_id liên kết trực tiếp tới borrow_details (chi tiết phiếu mượn của Circulation)
-- nên quét quá hạn dựa hoàn toàn vào dữ liệu mượn/trả. UNIQUE (borrow_detail_id, type) => mỗi cuốn chỉ có 1 dòng phạt
-- mỗi loại; quét lại nhiều lần chỉ CẬP NHẬT số ngày/tiền, không tạo bản ghi trùng.
--
-- notifications.dedup_key UNIQUE => cùng một nhắc nhở trong cùng ngày không bị tạo/gửi 2 lần.
-- email_status: pending (chờ gửi) | sent (đã gửi) | failed (lỗi, sẽ thử lại) | skipped (không có email / chưa bật SMTP)

CREATE TABLE IF NOT EXISTS penalties (
    id             INT AUTO_INCREMENT PRIMARY KEY,
    borrow_detail_id INT NOT NULL,
    reader_id      INT NOT NULL,
    type           ENUM('overdue','lost','damaged') NOT NULL DEFAULT 'overdue',
    days_overdue   INT NOT NULL DEFAULT 0,
    amount         DECIMAL(12,0) NOT NULL DEFAULT 0,
    status         ENUM('unpaid','paid','waived') NOT NULL DEFAULT 'unpaid',
    note           VARCHAR(255) NULL,
    created_at     DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at     DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    paid_at        DATETIME NULL,
    UNIQUE KEY uq_penalty_detail_type (borrow_detail_id, type),
    INDEX idx_penalty_reader_status (reader_id, status),
    CONSTRAINT fk_penalty_detail FOREIGN KEY (borrow_detail_id) REFERENCES borrow_details(id) ON DELETE CASCADE,
    CONSTRAINT fk_penalty_reader FOREIGN KEY (reader_id)      REFERENCES readers(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS notifications (
    id             INT AUTO_INCREMENT PRIMARY KEY,
    reader_id      INT NOT NULL,
    borrow_detail_id INT NULL,
    type           ENUM('due_soon','overdue','fine','card_locked') NOT NULL,
    title          VARCHAR(200) NOT NULL,
    message        TEXT NOT NULL,
    dedup_key      VARCHAR(100) NULL UNIQUE,
    is_read        TINYINT(1) NOT NULL DEFAULT 0,
    email_status   ENUM('pending','sent','failed','skipped') NOT NULL DEFAULT 'pending',
    email_error    VARCHAR(255) NULL,
    email_sent_at  DATETIME NULL,
    created_at     DATETIME DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_notif_reader (reader_id, is_read),
    INDEX idx_notif_email (email_status),
    CONSTRAINT fk_notif_reader FOREIGN KEY (reader_id)      REFERENCES readers(id) ON DELETE CASCADE,
    CONSTRAINT fk_notif_detail FOREIGN KEY (borrow_detail_id) REFERENCES borrow_details(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
