CREATE DATABASE IF NOT EXISTS icp_db
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE icp_db;

CREATE TABLE IF NOT EXISTS users (
    user_id         INT AUTO_INCREMENT PRIMARY KEY,
    full_name       VARCHAR(100) NOT NULL,
    email           VARCHAR(120) NOT NULL UNIQUE,
    password_hash   VARCHAR(255) NOT NULL,
    role            ENUM('student','employer','admin') NOT NULL DEFAULT 'student',
    account_status  ENUM('active','suspended')         NOT NULL DEFAULT 'active',
    created_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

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

-- ---------- Employer Profile & Opportunity (Fedaa, Phase 4) ----------
CREATE TABLE IF NOT EXISTS employer_profiles (
    employer_profile_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id             INT NOT NULL UNIQUE,
    organization_name   VARCHAR(150) NOT NULL,
    description         TEXT,
    industry            VARCHAR(100),
    website             VARCHAR(255),
    organization_size   VARCHAR(30),
    location            VARCHAR(120),
    contact_email       VARCHAR(120),
    contact_phone       VARCHAR(30),
    verification_status ENUM('pending','approved','rejected') NOT NULL DEFAULT 'pending',
    created_at          TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at          TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_employer_user FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS opportunities (
    opportunity_id           INT AUTO_INCREMENT PRIMARY KEY,
    employer_profile_id      INT NOT NULL,
    title                    VARCHAR(150) NOT NULL,
    description              TEXT,
    type                     VARCHAR(30),
    location                 VARCHAR(120),
    remote_status            ENUM('on_site','remote','hybrid') DEFAULT NULL,
    eligibility              TEXT,
    required_skills          TEXT,
    application_instructions TEXT,
    deadline                 DATE DEFAULT NULL,
    status                   ENUM('draft','published','closed','archived','hidden') NOT NULL DEFAULT 'draft',
    published_at             DATETIME DEFAULT NULL,
    created_at               TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at               TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_opp_employer FOREIGN KEY (employer_profile_id)
        REFERENCES employer_profiles(employer_profile_id) ON DELETE CASCADE,
    INDEX idx_opp_status_deadline (status, deadline)
);




