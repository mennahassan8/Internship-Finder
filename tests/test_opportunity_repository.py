"""Unit tests for OpportunityRepository (fake connection, no MySQL)."""

import os
import sys
from datetime import date, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from app.models.opportunity import OPPORTUNITY_COLUMNS, Opportunity  # noqa: E402
from app.repositories.opportunity_repository import (  # noqa: E402
    OpportunityRepository,
)
from test_base_repository import FakeConnection  # noqa: E402


def opp_row(oid=1, status="published"):
    row = {
        "opportunity_id": oid,
        "employer_profile_id": 4,
        "title": "Python Intern",
        "description": "Build APIs",
        "type": "internship",
        "location": "Cairo",
        "remote_status": "on_site",
        "eligibility": "3rd year",
        "required_skills": "Python, SQL",
        "application_instructions": "Apply online",
        "deadline": date.today() + timedelta(days=10),
        "status": status,
        "published_at": None,
        "created_at": None,
        "updated_at": None,
        "profile_employer_profile_id": 4,
        "organization_user_id": 9,
        "organization_name": "Brightworks",
        "organization_description": "Tech",
        "organization_industry": "Software",
        "organization_location": "Cairo",
        "organization_website": None,
        "organization_size": "51-200",
        "contact_email": "hr@example.com",
        "contact_phone": None,
    }
    return row


def test_get_by_id_and_listings_return_opportunity_models():
    plain = {k: v for k, v in opp_row().items() if k in OPPORTUNITY_COLUMNS}
    conn = FakeConnection(one=plain)
    repo = OpportunityRepository(conn)

    found = repo.get_by_id(1)
    assert isinstance(found, Opportunity)
    assert found.title == "Python Intern"
    assert conn.cursors[0].calls[0] == (
        "SELECT * FROM opportunities WHERE opportunity_id = %s", (1,)
    )

    listed_conn = FakeConnection(rows=[plain])
    items = OpportunityRepository(listed_conn).list_by_employer(4)
    assert isinstance(items[0], Opportunity)
    assert "status <> 'archived'" in listed_conn.cursors[0].calls[0][0]
    archived = OpportunityRepository(FakeConnection(rows=[]))
    assert archived.list_archived_by_employer(4) == []

    missing = OpportunityRepository(FakeConnection(one=None))
    assert missing.get_by_id(999) is None


def test_create_draft_is_parameterized_and_returns_id():
    conn = FakeConnection()
    repo = OpportunityRepository(conn)

    oid = repo.create_draft(4, "New role", type="internship", deadline=None)

    assert oid == 7
    sql, params = conn.cursors[0].calls[0]
    assert "INSERT INTO opportunities" in sql and "'draft'" in sql
    assert params[:2] == (4, "New role")
    assert "New role" not in sql
    assert conn.commits == 1


def test_update_publish_and_set_status_keep_sql_in_repository():
    conn = FakeConnection()
    repo = OpportunityRepository(conn)
    listing = Opportunity(opportunity_id=12, employer_profile_id=4, title="Old")

    repo.update(listing, "New", description="Desc")
    repo.publish(listing)
    repo.set_status(listing, "closed")

    calls = [call for cursor in conn.cursors for call in cursor.calls]
    sqls = [sql for sql, _ in calls]
    assert any(s.startswith("UPDATE opportunities SET title") for s in sqls)
    assert any("published_at = NOW()" in s for s in sqls)
    assert sqls[-1] == "UPDATE opportunities SET status = %s WHERE opportunity_id = %s"
    assert calls[-1][1] == ("closed", 12)
    assert conn.commits == 3

    try:
        repo.set_status(listing, "not-a-status")
    except ValueError:
        pass
    else:
        raise AssertionError("invalid status must be rejected")


def test_public_views_return_bundles_with_domain_models():
    conn = FakeConnection(rows=[opp_row(status="published")], one=opp_row())
    repo = OpportunityRepository(conn)

    published = repo.list_published()
    assert isinstance(published[0]["opportunity"], Opportunity)
    assert published[0]["organization"]["organization_name"] == "Brightworks"
    assert "o.status = 'published'" in conn.cursors[0].calls[0][0]

    found = repo.find_public(1)
    assert isinstance(found["opportunity"], Opportunity)
    assert "NOT IN ('draft', 'archived', 'hidden')" in conn.cursors[1].calls[0][0]
    assert conn.commits == 0


def test_search_query_is_parameterized_and_search_hydrates_models():
    sql, params = OpportunityRepository.build_search_query(
        q="python", employer="Brightworks", sort="newest", limit=10, page=2
    )

    assert "python" not in sql and "Brightworks" not in sql
    assert sql.count("%s") >= 3
    assert params[-2:] == [10, 10]

    conn = FakeConnection(rows=[opp_row()])
    results = OpportunityRepository(conn).search(q="python")
    assert isinstance(results[0]["opportunity"], Opportunity)
    assert results[0]["organization"]["organization_name"] == "Brightworks"
