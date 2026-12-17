-- Migration 007: add interviews.replaces_interview_id where the table already
-- existed without it. Safe to run more than once.
USE icp_db;

SET @missing := (SELECT COUNT(*) = 0 FROM INFORMATION_SCHEMA.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'interviews'
      AND COLUMN_NAME = 'replaces_interview_id');
SET @sql := IF(@missing,
    'ALTER TABLE interviews ADD COLUMN replaces_interview_id INT NULL AFTER application_id, ADD CONSTRAINT fk_interview_replaces FOREIGN KEY (replaces_interview_id) REFERENCES interviews(interview_id) ON DELETE SET NULL',
    'SELECT 1');
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;
