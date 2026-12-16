-- Khởi tạo cơ sở dữ liệu Quản lý Thư viện UED (MySQL)
CREATE DATABASE IF NOT EXISTS ued_library
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE ued_library;

CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(100) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    full_name VARCHAR(150) NOT NULL,
    role ENUM('admin','librarian','lecturer','student') NOT NULL DEFAULT 'student',
    is_active TINYINT(1) NOT NULL DEFAULT 1,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS faculties (
    id INT AUTO_INCREMENT PRIMARY KEY,
    code VARCHAR(20) NOT NULL UNIQUE,
    name VARCHAR(150) NOT NULL UNIQUE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS readers (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NULL UNIQUE,
    reader_code VARCHAR(30) NOT NULL UNIQUE,
    reader_type ENUM('student','lecturer') NOT NULL DEFAULT 'student',
    full_name VARCHAR(150) NOT NULL,
    faculty_id INT NULL,
    class_name VARCHAR(50),
    email VARCHAR(150) UNIQUE,
    phone VARCHAR(20),
    card_number VARCHAR(50) NOT NULL UNIQUE,
    card_issued_date DATE,
    card_expiry_date DATE,
    card_status ENUM('active','locked','expired') NOT NULL DEFAULT 'active',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_readers_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL,
    CONSTRAINT fk_readers_faculty FOREIGN KEY (faculty_id) REFERENCES faculties(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
