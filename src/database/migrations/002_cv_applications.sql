-- Migration 002: CV Management & Applications (Menna, Phase 4: FR-05, FR-06, FR-19, FR-20)
-- Safe to run more than once on an existing icp_db database.
USE icp_db;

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
    current_status     ENUM('submitted','under_review','shortlisted','accepted','rejected')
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
