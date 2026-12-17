-- Migration 005: Interviews table (Menna, Phase 5: FR-23, FR-24)
-- Safe to run more than once on an existing icp_db database.
USE icp_db;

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
