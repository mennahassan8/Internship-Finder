-- Idempotent migration for existing ICP databases (MySQL 8).
-- Round 2: split the human-readable `location` into structured city/country and
-- add the required organization_type dropdown value. `location` is kept and
-- remains the value used by search/details pages. Safe to run twice.
USE icp_db;

SET @sql = (
    SELECT IF(
        COUNT(*) = 0,
        'ALTER TABLE employer_profiles ADD COLUMN city VARCHAR(60) DEFAULT NULL AFTER location',
        'DO 0'
    )
    FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE()
      AND TABLE_NAME = 'employer_profiles'
      AND COLUMN_NAME = 'city'
);
PREPARE add_city FROM @sql;
EXECUTE add_city;
DEALLOCATE PREPARE add_city;

SET @sql = (
    SELECT IF(
        COUNT(*) = 0,
        'ALTER TABLE employer_profiles ADD COLUMN country VARCHAR(100) DEFAULT NULL AFTER city',
        'DO 0'
    )
    FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE()
      AND TABLE_NAME = 'employer_profiles'
      AND COLUMN_NAME = 'country'
);
PREPARE add_country FROM @sql;
EXECUTE add_country;
DEALLOCATE PREPARE add_country;

SET @sql = (
    SELECT IF(
        COUNT(*) = 0,
        'ALTER TABLE employer_profiles ADD COLUMN organization_type VARCHAR(20) DEFAULT NULL AFTER country',
        'DO 0'
    )
    FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE()
      AND TABLE_NAME = 'employer_profiles'
      AND COLUMN_NAME = 'organization_type'
);
PREPARE add_organization_type FROM @sql;
EXECUTE add_organization_type;
DEALLOCATE PREPARE add_organization_type;

-- Backfill only rows that have a last comma and no structured values yet.
-- Existing location text is never rewritten here.
UPDATE employer_profiles
SET city = TRIM(SUBSTRING(location, 1,
              CHAR_LENGTH(location) - CHAR_LENGTH(SUBSTRING_INDEX(location, ',', -1)) - 1)),
    country = TRIM(SUBSTRING_INDEX(location, ',', -1))
WHERE location LIKE '%,%'
  AND (city IS NULL OR city = '')
  AND (country IS NULL OR country = '');
