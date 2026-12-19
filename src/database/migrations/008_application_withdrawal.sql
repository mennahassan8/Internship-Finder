-- Migration 008: Application withdrawal status (FR-31)
-- Safe to run more than once on an existing icp_db database.
USE icp_db;

ALTER TABLE applications
    MODIFY COLUMN current_status
    ENUM('submitted','under_review','shortlisted','accepted','rejected','withdrawn')
    NOT NULL DEFAULT 'submitted';
