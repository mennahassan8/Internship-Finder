import os
import re
from pathlib import Path

import pymysql
import pytest

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_SQL = ROOT / "src" / "database" / "schema.sql"
SEED_SQL = ROOT / "src" / "database" / "seed.sql"
MIGRATION_004 = ROOT / "src" / "database" / "migrations" / "006_reports_and_report_fk.sql"


def test_consolidated_schema_and_seed_files_cover_required_entities():
    schema = SCHEMA_SQL.read_text(encoding="utf-8")
    seed = SEED_SQL.read_text(encoding="utf-8")

    for table in (
        "users", "student_profiles", "employer_profiles", "opportunities",
        "cvs", "applications", "application_status_history", "interviews",
        "saved_opportunities", "notifications", "reports", "moderation_actions",
    ):
        assert f"CREATE TABLE IF NOT EXISTS {table}" in schema

    assert "CONSTRAINT fk_moderation_report FOREIGN KEY (report_id)" in schema
    assert "REFERENCES reports(report_id)" in schema
    assert "'hidden'" in schema
    assert not (ROOT / "src" / "database" / "seed_employer.sql").exists()
    assert not (ROOT / "src" / "database" / "seed_cv_applications.sql").exists()

    for email in (
        "admin@icp.edu", "maya@university.edu", "omar@university.edu",
        "laila@university.edu", "hr@brightworks.com", "jobs@niletech.com",
        "suspended.hr@example.com", "rejected.hr@example.com",
    ):
        assert email in seed

    for state in ("'draft'", "'published'", "'closed'", "'archived'", "'hidden'"):
        assert state in seed
    for rep_status in ("'open'", "'dismissed'", "'actioned'"):
        assert rep_status in seed


def _split_sql_statements(sql_text):
    # Strip -- line comments then split on semicolons for PyMySQL execution
    lines = [
        line for line in sql_text.splitlines()
        if not line.lstrip().startswith("--")
    ]
    cleaned = "\n".join(lines)
    return [stmt.strip() for stmt in cleaned.split(";") if stmt.strip()]


def test_schema_and_seed_smoke_against_mysql_when_available():
    """Run schema -> seed -> seed again -> migration 004 on a throwaway DB if MySQL is up."""
    if os.getenv("RUN_MYSQL_SMOKE") != "1":
        pytest.skip("Set RUN_MYSQL_SMOKE=1 with a running MySQL 8 server to execute live DB smoke test.")

    host = os.getenv("DB_HOST", "127.0.0.1")
    port = int(os.getenv("DB_PORT", "3306"))
    user = os.getenv("DB_USER", "root")
    password = os.getenv("DB_PASSWORD", "")
    smoke_db = f"icp_smoke_{os.getpid()}"

    try:
        conn = pymysql.connect(host=host, port=port, user=user, password=password, autocommit=True)
    except pymysql.MySQLError as exc:
        pytest.skip(f"MySQL server not reachable for smoke test: {exc}")

    try:
        schema_sql = re.sub(r"\bicp_db\b", smoke_db, SCHEMA_SQL.read_text(encoding="utf-8"))
        seed_sql = re.sub(r"\bicp_db\b", smoke_db, SEED_SQL.read_text(encoding="utf-8"))
        mig_sql = re.sub(r"\bicp_db\b", smoke_db, MIGRATION_004.read_text(encoding="utf-8"))

        with conn.cursor() as cur:
            for stmt in _split_sql_statements(schema_sql):
                cur.execute(stmt)
            for stmt in _split_sql_statements(seed_sql):
                cur.execute(stmt)
            # Idempotency: run seed a second time
            for stmt in _split_sql_statements(seed_sql):
                cur.execute(stmt)
            # Idempotent migration 004 on top
            for stmt in _split_sql_statements(mig_sql):
                cur.execute(stmt)

            cur.execute(
                "SELECT COUNT(*) FROM information_schema.TABLE_CONSTRAINTS "
                "WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'moderation_actions' "
                "AND CONSTRAINT_NAME = 'fk_moderation_report' AND CONSTRAINT_TYPE = 'FOREIGN KEY'",
                (smoke_db,),
            )
            assert cur.fetchone()[0] == 1

            cur.execute(f"SELECT COUNT(*) FROM {smoke_db}.users WHERE email = 'admin@icp.edu'")
            assert cur.fetchone()[0] == 1

        # Regression: Report.find_detail joins reports and opportunities that both
        # have status/created_at columns; the report status must not overwrite the
        # opportunity status (FR-28 moderation detail page).
        from app import create_app
        from app.config import Config
        from app.models.report import Report

        class SmokeConfig(Config):
            DB_NAME = smoke_db

        app = create_app(SmokeConfig)
        with app.app_context():
            open_detail = Report.find_detail(1)
            assert open_detail["report"].status == "open"
            assert open_detail["opportunity"].status == "published"
            assert open_detail["opportunity"].title == "Part-Time QA Associate"
            hidden_detail = Report.find_detail(4)
            assert hidden_detail["report"].status == "actioned"
            assert hidden_detail["opportunity"].status == "hidden"
    finally:
        with conn.cursor() as cur:
            cur.execute(f"DROP DATABASE IF EXISTS {smoke_db}")
        conn.close()
