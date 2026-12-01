-- ICP database schema (MySQL 8, InnoDB) – Design Document section 4.4
-- Each member adds their own tables below their section.
-- Run:  mysql -u root -p < src/database/schema.sql

CREATE DATABASE IF NOT EXISTS icp_db
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE icp_db;

-- ============================================================
-- Rozina Ahmed – Authentication & Student Profile
-- ============================================================

CREATE TABLE IF NOT EXISTS users (
    user_id         INT AUTO_INCREMENT PRIMARY KEY,
    full_name       VARCHAR(100) NOT NULL,
    email           VARCHAR(120) NOT NULL UNIQUE,
    password_hash   VARCHAR(255) NOT NULL,
    role            ENUM('student','employer','admin') NOT NULL DEFAULT 'student',
    account_status  ENUM('active','suspended')         NOT NULL DEFAULT 'active',
    created_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- One profile per student account (user_id UNIQUE).
-- Menna: cvs.student_profile_id and applications.student_profile_id reference this table.
CREATE TABLE IF NOT EXISTS student_profiles (
    student_profile_id  INT AUTO_INCREMENT PRIMARY KEY,
    user_id             INT NOT NULL UNIQUE,
    university          VARCHAR(100),
    program             VARCHAR(100),
    graduation_year     SMALLINT,
    skills              TEXT,
    interests           TEXT,
    experience_summary  TEXT,
    CONSTRAINT fk_student_profiles_user
        FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
) ENGINE=InnoDB;

-- ============================================================
-- Fedaa Attia – employer_profiles, opportunities
-- ============================================================

-- ============================================================
-- Menna Hassan – cvs, applications, application_status_history
-- ============================================================
