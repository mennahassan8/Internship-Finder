-- Consolidated schema for Internship & Career Portal (ICP), MySQL 8.
-- Idempotent strategy: CREATE DATABASE IF NOT EXISTS + CREATE TABLE IF NOT EXISTS,
-- ordered so every foreign-key target table is created before any table referencing it.
-- Safe to run on an empty server or re-run against an existing icp_db database.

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

-- ---------- Employer Profile & Opportunity ----------
CREATE TABLE IF NOT EXISTS employer_profiles (
    employer_profile_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id             INT NOT NULL UNIQUE,
    organization_name   VARCHAR(150) NOT NULL,
    description         TEXT,
    industry            VARCHAR(100),
    website             VARCHAR(255),
    organization_size   VARCHAR(30),
    location            VARCHAR(120),
    city                VARCHAR(60) DEFAULT NULL,
    country             VARCHAR(100) DEFAULT NULL,
    organization_type   VARCHAR(20) DEFAULT NULL,
    contact_email       VARCHAR(120),
    contact_phone       VARCHAR(40),
    verification_status ENUM('pending','approved','rejected') NOT NULL DEFAULT 'pending',
    created_at          TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at          TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_employer_user FOREIGN KEY (user_id)
        REFERENCES users(user_id) ON DELETE CASCADE
) ENGINE=InnoDB;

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
) ENGINE=InnoDB;

-- ---------- CV Management, Applications & Interviews ----------
CREATE TABLE IF NOT EXISTS cvs (
    cv_id              INT AUTO_INCREMENT PRIMARY KEY,
    student_profile_id INT NOT NULL,
    file_name          VARCHAR(255) NOT NULL,
    file_type          VARCHAR(20)  NOT NULL DEFAULT 'pdf',
    file_size_bytes    INT          NOT NULL,
    storage_reference  VARCHAR(255) NOT NULL,
    is_active          BOOLEAN      NOT NULL DEFAULT TRUE,
    uploaded_at        DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_cvs_student FOREIGN KEY (student_profile_id)
        REFERENCES student_profiles(student_profile_id) ON DELETE CASCADE,
    CONSTRAINT chk_cvs_size CHECK (file_size_bytes > 0 AND file_size_bytes <= 5242880),
    INDEX idx_cvs_student_active (student_profile_id, is_active)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS applications (
    application_id     INT AUTO_INCREMENT PRIMARY KEY,
    student_profile_id INT NOT NULL,
    opportunity_id     INT NOT NULL,
    cv_id              INT NULL,
    cover_message      TEXT NULL,
    current_status     ENUM('submitted','under_review','shortlisted','accepted','rejected','withdrawn')
                       NOT NULL DEFAULT 'submitted',
    submitted_at       DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_app_student FOREIGN KEY (student_profile_id)
        REFERENCES student_profiles(student_profile_id) ON DELETE CASCADE,
    CONSTRAINT fk_app_opportunity FOREIGN KEY (opportunity_id)
        REFERENCES opportunities(opportunity_id) ON DELETE CASCADE,
    CONSTRAINT fk_app_cv FOREIGN KEY (cv_id)
        REFERENCES cvs(cv_id) ON DELETE SET NULL,
    UNIQUE KEY uq_applications_student_opportunity (student_profile_id, opportunity_id),
    INDEX idx_applications_student_submitted (student_profile_id, submitted_at),
    INDEX idx_applications_opportunity (opportunity_id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS application_status_history (
    history_id     INT AUTO_INCREMENT PRIMARY KEY,
    application_id INT NOT NULL,
    changed_by     INT NOT NULL,
    old_status     VARCHAR(20) NOT NULL DEFAULT '',
    new_status     VARCHAR(20) NOT NULL,
    changed_at     DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    change_note    VARCHAR(255) NULL,
    CONSTRAINT fk_hist_application FOREIGN KEY (application_id)
        REFERENCES applications(application_id) ON DELETE CASCADE,
    CONSTRAINT fk_hist_user FOREIGN KEY (changed_by)
        REFERENCES users(user_id),
    INDEX idx_hist_app (application_id, changed_at)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS interviews (
    interview_id          INT AUTO_INCREMENT PRIMARY KEY,
    application_id        INT NOT NULL,
    replaces_interview_id INT NULL,
    scheduled_at          DATETIME NOT NULL,
    mode                  ENUM('online','in_person','phone') NOT NULL,
    meeting_details       VARCHAR(255) NULL,
    status                ENUM('scheduled','rescheduled','cancelled') NOT NULL DEFAULT 'scheduled',
    created_at            DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_interview_application FOREIGN KEY (application_id)
        REFERENCES applications(application_id) ON DELETE CASCADE,
    CONSTRAINT fk_interview_replaces FOREIGN KEY (replaces_interview_id)
        REFERENCES interviews(interview_id) ON DELETE SET NULL,
    INDEX idx_interview_app (application_id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS saved_opportunities (
    saved_opportunity_id INT AUTO_INCREMENT PRIMARY KEY,
    student_profile_id   INT NOT NULL,
    opportunity_id       INT NOT NULL,
    saved_at             DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_saved_student FOREIGN KEY (student_profile_id)
        REFERENCES student_profiles(student_profile_id) ON DELETE CASCADE,
    CONSTRAINT fk_saved_opportunity FOREIGN KEY (opportunity_id)
        REFERENCES opportunities(opportunity_id) ON DELETE CASCADE,
    UNIQUE KEY uq_saved_student_opportunity (student_profile_id, opportunity_id),
    INDEX idx_saved_student_saved_at (student_profile_id, saved_at)
) ENGINE=InnoDB;

-- ---------- Notifications, Reports & Moderation ----------
CREATE TABLE IF NOT EXISTS notifications (
    notification_id   INT AUTO_INCREMENT PRIMARY KEY,
    user_id           INT NOT NULL,
    message           VARCHAR(255) NOT NULL,
    notification_type VARCHAR(40) NOT NULL,
    created_at        DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    read_at           DATETIME NULL,
    CONSTRAINT fk_notifications_user FOREIGN KEY (user_id)
        REFERENCES users(user_id) ON DELETE CASCADE,
    INDEX idx_notif_user_read (user_id, read_at)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS reports (
    report_id        INT AUTO_INCREMENT PRIMARY KEY,
    reporter_user_id INT NOT NULL,
    opportunity_id   INT NOT NULL,
    reason           ENUM('suspicious_scam','misleading_information',
                          'inappropriate_content','discriminatory','other') NOT NULL,
    description      TEXT NULL,
    status           ENUM('open','dismissed','actioned') NOT NULL DEFAULT 'open',
    created_at       DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    resolved_at      DATETIME NULL,
    CONSTRAINT fk_reports_reporter FOREIGN KEY (reporter_user_id)
        REFERENCES users(user_id),
    CONSTRAINT fk_reports_opportunity FOREIGN KEY (opportunity_id)
        REFERENCES opportunities(opportunity_id) ON DELETE CASCADE,
    INDEX idx_reports_status (status),
    INDEX idx_reports_opportunity (opportunity_id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS moderation_actions (
    action_id      INT AUTO_INCREMENT PRIMARY KEY,
    admin_id       INT NOT NULL,
    report_id      INT NULL,
    opportunity_id INT NULL,
    target_user_id INT NULL,
    action_type    ENUM('approve_employer','reject_employer','hide_listing',
                        'dismiss_report','suspend','reactivate') NOT NULL,
    action_note    VARCHAR(255) NULL,
    created_at     DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_moderation_admin FOREIGN KEY (admin_id)
        REFERENCES users(user_id),
    CONSTRAINT fk_moderation_report FOREIGN KEY (report_id)
        REFERENCES reports(report_id),
    CONSTRAINT fk_moderation_target FOREIGN KEY (target_user_id)
        REFERENCES users(user_id),
    CONSTRAINT fk_moderation_opportunity FOREIGN KEY (opportunity_id)
        REFERENCES opportunities(opportunity_id),
    INDEX idx_moderation_created (created_at)
) ENGINE=InnoDB;


SET @sql = (
    SELECT IF(
        COUNT(*) = 0,
        'CREATE INDEX idx_opp_title ON opportunities (title)',
        'DO 0'
    )
    FROM information_schema.STATISTICS
    WHERE TABLE_SCHEMA = DATABASE()
      AND TABLE_NAME = 'opportunities'
      AND INDEX_NAME = 'idx_opp_title'
);
PREPARE add_idx_opp_title FROM @sql;
EXECUTE add_idx_opp_title;
DEALLOCATE PREPARE add_idx_opp_title;
SET @sql = (
    SELECT IF(
        COUNT(*) = 0,
        'CREATE FULLTEXT INDEX ft_opp_title_skills ON opportunities (title, required_skills)',
        'DO 0'
    )
    FROM information_schema.STATISTICS
    WHERE TABLE_SCHEMA = DATABASE()
      AND TABLE_NAME = 'opportunities'
      AND INDEX_NAME = 'ft_opp_title_skills'
);
PREPARE add_ft_opp_title_skills FROM @sql;
EXECUTE add_ft_opp_title_skills;
DEALLOCATE PREPARE add_ft_opp_title_skills;
SET @sql = (
    SELECT IF(
        COUNT(*) = 0,
        'CREATE INDEX idx_emp_org ON employer_profiles (organization_name)',
        'DO 0'
    )
    FROM information_schema.STATISTICS
    WHERE TABLE_SCHEMA = DATABASE()
      AND TABLE_NAME = 'employer_profiles'
      AND INDEX_NAME = 'idx_emp_org'
);
PREPARE add_idx_emp_org FROM @sql;
EXECUTE add_idx_emp_org;
DEALLOCATE PREPARE add_idx_emp_org;
SET @sql = (
    SELECT IF(
        COUNT(*) = 0,
        'CREATE INDEX idx_opp_deadline ON opportunities (deadline)',
        'DO 0'
    )
    FROM information_schema.STATISTICS
    WHERE TABLE_SCHEMA = DATABASE()
      AND TABLE_NAME = 'opportunities'
      AND INDEX_NAME = 'idx_opp_deadline'
);
PREPARE add_idx_opp_deadline FROM @sql;
EXECUTE add_idx_opp_deadline;
DEALLOCATE PREPARE add_idx_opp_deadline;
SET @sql = (
    SELECT IF(
        COUNT(*) = 0,
        'CREATE INDEX idx_opp_status_deadline ON opportunities (status, deadline)',
        'DO 0'
    )
    FROM information_schema.STATISTICS
    WHERE TABLE_SCHEMA = DATABASE()
      AND TABLE_NAME = 'opportunities'
      AND INDEX_NAME = 'idx_opp_status_deadline'
);
PREPARE add_idx_opp_status_deadline FROM @sql;
EXECUTE add_idx_opp_status_deadline;
DEALLOCATE PREPARE add_idx_opp_status_deadline;
