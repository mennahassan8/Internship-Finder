"""Unit tests for ReportRepository (fake connection, no MySQL)."""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from app.models.opportunity import Opportunity  # noqa: E402
from app.models.report import Report  # noqa: E402
from app.repositories.report_repository import ReportRepository  # noqa: E402
from test_base_repository import FakeConnection  # noqa: E402


def test_create_validates_reason_and_is_parameterized():
    conn = FakeConnection()
    repo = ReportRepository(conn)

    report_id = repo.create(9, 4, "suspicious_scam", "Looks fake")

    assert report_id == 7
    sql, params = conn.cursors[0].calls[0]
    assert "INSERT INTO reports" in sql and "'open'" in sql
    assert params == (9, 4, "suspicious_scam", "Looks fake")
    assert "suspicious_scam" not in sql
    assert conn.commits == 1

    try:
        repo.create(9, 4, "unknown-reason")
    except ValueError:
        pass
    else:
        raise AssertionError("invalid reason must be rejected")


def test_get_by_id_and_has_open_report_return_domain_or_bool():
    row = {
        "report_id": 2, "reporter_user_id": 9, "opportunity_id": 4,
        "reason": "other", "description": None, "status": "open",
        "created_at": None, "resolved_at": None,
    }
    repo = ReportRepository(FakeConnection(one=row))
    found = repo.get_by_id(2)
    assert isinstance(found, Report) and found.is_open()

    yes = ReportRepository(FakeConnection(one={"1": 1}))
    assert yes.has_open_report(9, 4) is True
    no = ReportRepository(FakeConnection(one=None))
    assert no.has_open_report(9, 4) is False
    assert no.db.cursors[0].calls[0][1] == (9, 4)


def test_list_open_returns_bundles_with_report_models():
    conn = FakeConnection(rows=[{
        "report_id": 2, "reporter_user_id": 9, "opportunity_id": 4,
        "reason": "other", "description": None, "status": "open",
        "created_at": None, "resolved_at": None,
        "opportunity_title": "Intern", "opportunity_status": "published",
        "employer_name": "Brightworks", "employer_user_id": 20,
        "reporter_name": "Sara", "reporter_email": "sara@example.com",
    }])
    bundles = ReportRepository(conn).list_open()

    assert isinstance(bundles[0]["report"], Report)
    assert bundles[0]["employer_name"] == "Brightworks"
    assert "WHERE r.status = 'open'" in conn.cursors[0].calls[0][0]
    assert conn.commits == 0


def test_find_detail_returns_report_opportunity_and_display_bundles():
    from app.models.opportunity import OPPORTUNITY_COLUMNS

    row = {
        "report_id": 2, "reporter_user_id": 9,
        "report_opportunity_id": 4, "reason": "other", "description": None,
        "report_status": "open", "report_created_at": None,
        "report_resolved_at": None,
        "ep_id": 4, "employer_user_id": 20,
        "organization_name": "Brightworks", "employer_industry": "Tech",
        "employer_location": "Cairo", "reporter_name": "Sara",
        "reporter_email": "sara@example.com",
    }
    for column in OPPORTUNITY_COLUMNS:
        row[f"opp_{column}"] = 1 if column.endswith("_id") else "value"

    detail = ReportRepository(FakeConnection(one=row)).find_detail(2)

    assert isinstance(detail["report"], Report)
    assert isinstance(detail["opportunity"], Opportunity)
    assert detail["organization"]["organization_name"] == "Brightworks"
    assert detail["reporter"]["full_name"] == "Sara"


def test_resolve_methods_return_rowcount_and_use_parameters():
    conn = FakeConnection(rowcount=1)
    repo = ReportRepository(conn)

    assert repo.resolve(2, "dismissed") == 1
    assert conn.cursors[0].calls[0][1] == ("dismissed", 2)
    assert repo.resolve_open_for_opportunity(
        4, "actioned", exclude_report_id=2, commit=False
    ) == 1
    sql, params = conn.cursors[1].calls[0]
    assert "report_id <> %s" in sql
    assert params == ("actioned", 4, 2)
    assert conn.commits == 1  # the second call left the transaction to the service
