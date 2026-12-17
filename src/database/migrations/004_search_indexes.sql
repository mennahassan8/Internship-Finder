-- Migration 004: Search Performance Indexes (Nehal, Phase 4: NFR-01)
-- Safe to run more than once on an existing icp_db database (MySQL 8).
USE icp_db;

-- 1. opportunities(title) for title prefix search and sorting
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

-- 2. FULLTEXT index on opportunities(title, required_skills) for keyword & skill search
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

-- 3. employer_profiles(organization_name) for employer search and join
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

-- 4. opportunities(deadline) for deadline filter and sort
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

-- 5. opportunities(status, deadline) for default published & open filter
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
