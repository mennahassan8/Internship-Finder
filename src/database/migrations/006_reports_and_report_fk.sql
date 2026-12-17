-- Idempotent migration for existing ICP databases (MySQL 8).
-- Phase 5 (FR-27, FR-28): create reports table if missing, add FK from
-- moderation_actions.report_id -> reports.report_id if missing, and ensure
-- opportunities.status includes 'hidden'. Safe to run more than once.
USE icp_db;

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

SET @sql = (
    SELECT IF(
        EXISTS (
            SELECT 1 FROM information_schema.TABLES
            WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'moderation_actions'
        )
        AND NOT EXISTS (
            SELECT 1 FROM information_schema.TABLE_CONSTRAINTS
            WHERE TABLE_SCHEMA = DATABASE()
              AND TABLE_NAME = 'moderation_actions'
              AND CONSTRAINT_TYPE = 'FOREIGN KEY'
              AND CONSTRAINT_NAME = 'fk_moderation_report'
        ),
        'ALTER TABLE moderation_actions ADD CONSTRAINT fk_moderation_report FOREIGN KEY (report_id) REFERENCES reports(report_id)',
        'DO 0'
    )
);
PREPARE add_report_fk FROM @sql;
EXECUTE add_report_fk;
DEALLOCATE PREPARE add_report_fk;

SET @sql = (
    SELECT IF(
        EXISTS (
            SELECT 1 FROM information_schema.COLUMNS
            WHERE TABLE_SCHEMA = DATABASE()
              AND TABLE_NAME = 'opportunities'
              AND COLUMN_NAME = 'status'
              AND LOCATE('''hidden''', COLUMN_TYPE) = 0
        ),
        'ALTER TABLE opportunities MODIFY COLUMN status ENUM(''draft'',''published'',''closed'',''archived'',''hidden'') NOT NULL DEFAULT ''draft''',
        'DO 0'
    )
);
PREPARE add_hidden_status FROM @sql;
EXECUTE add_hidden_status;
DEALLOCATE PREPARE add_hidden_status;
