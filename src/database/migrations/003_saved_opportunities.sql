-- Migration 003: Saved Opportunities (Nehal, Phase 4: FR-17, FR-18)
-- Safe to run more than once on an existing icp_db database.
USE icp_db;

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
