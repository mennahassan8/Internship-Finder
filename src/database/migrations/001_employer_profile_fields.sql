-- Idempotent migration for existing ICP databases (MySQL 8).
-- Adds the organization-profile fields used by FR-07. Safe to run twice.
-- Fresh installs already get these columns from schema.sql.
USE icp_db;

SET @sql = (
    SELECT IF(
        COUNT(*) = 0,
        'ALTER TABLE employer_profiles ADD COLUMN website VARCHAR(255) DEFAULT NULL AFTER industry',
        'DO 0'
    )
    FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE()
      AND TABLE_NAME = 'employer_profiles'
      AND COLUMN_NAME = 'website'
);
PREPARE add_website FROM @sql;
EXECUTE add_website;
DEALLOCATE PREPARE add_website;

SET @sql = (
    SELECT IF(
        COUNT(*) = 0,
        'ALTER TABLE employer_profiles ADD COLUMN organization_size VARCHAR(30) DEFAULT NULL AFTER website',
        'DO 0'
    )
    FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE()
      AND TABLE_NAME = 'employer_profiles'
      AND COLUMN_NAME = 'organization_size'
);
PREPARE add_organization_size FROM @sql;
EXECUTE add_organization_size;
DEALLOCATE PREPARE add_organization_size;
