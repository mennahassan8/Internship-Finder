from datetime import date, datetime, timedelta
import os
import sys

import pytest

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

import search_perf_test  # noqa: E402
from app.models import opportunity as opp_mod  # noqa: E402
from app.models.opportunity import (DEFAULT_SEARCH_LIMIT, MAX_SEARCH_LIMIT,
                                    Opportunity)  # noqa: E402
from app.repositories.opportunity_search_repository import \
    OpportunitySearchRepository  # noqa: E402
from database import seed_perf_data  # noqa: E402

FUTURE = date.today() + timedelta(days=30)
PAST = date.today() - timedelta(days=2)


def _sample_opp(oid=1, status="published", deadline=FUTURE, title="Software Engineering Intern"):
    return Opportunity(
        opportunity_id=oid,
        employer_profile_id=1,
        title=title,
        description="Build product features.",
        type="internship",
        location="Cairo, Egypt",
        remote_status="hybrid",
        eligibility="3rd- or 4th-year CS students.",
        required_skills="Python, SQL, Flask",
        application_instructions="Submit CV via ICP.",
        deadline=deadline,
        status=status,
        published_at=datetime(2026, 12, 1, 10, 0),
    )


# ---------- Opportunity.build_search_query & Opportunity.search ----------

def test_build_search_query_default_uses_status_deadline_and_limit_10():
    sql, params = Opportunity.build_search_query()
    assert "o.status = 'published'" in sql
    assert "o.deadline >= CURDATE()" in sql
    assert "ORDER BY o.published_at DESC, o.opportunity_id DESC" in sql
    assert sql.endswith("LIMIT %s OFFSET %s")
    assert params == [DEFAULT_SEARCH_LIMIT, 0]


def test_build_search_query_uses_fulltext_and_prefix_without_leading_wildcards():
    sql, params = Opportunity.build_search_query(
        q="software",
        employer="Vodafone",
        opp_type="internship",
        location="Cairo",
        skill="python",
        deadline="2027-01-31",
        sort="relevance",
        limit=10,
        page=2,
    )
    assert "MATCH(o.title, o.required_skills) AGAINST (%s IN NATURAL LANGUAGE MODE)" in sql
    assert "ep.organization_name LIKE %s" in sql
    assert "o.location LIKE %s" in sql
    assert "o.deadline <= %s" in sql
    assert "ORDER BY MATCH(o.title, o.required_skills)" in sql
    # No leading wildcard on indexed title/employer/location columns
    assert "%software%" not in params
    assert "%Vodafone%" not in params
    assert "%Cairo%" not in params
    assert "software%" in params
    assert "Vodafone%" in params
    assert "Cairo%" in params
    # Page 2 with limit 10 -> offset 10
    assert params[-2:] == [10, 10]


def test_build_search_query_remote_location_short_terms_and_clamping():
    sql, params = Opportunity.build_search_query(
        q="ai",
        location="Remote",
        skill="go",
        sort="'; DROP TABLE opportunities; --",
        limit=500,
        page=-3,
    )
    assert "o.remote_status = 'remote'" in sql
    assert "o.title LIKE %s OR ep.organization_name LIKE %s" in sql
    assert "o.required_skills LIKE %s" in sql
    assert "DROP TABLE" not in sql
    assert "ORDER BY o.published_at DESC, o.opportunity_id DESC" in sql
    assert params[-2:] == [MAX_SEARCH_LIMIT, 0]


def test_opportunity_search_executes_sql_and_hydrates_models(monkeypatch):
    row = {
        "opportunity_id": 7,
        "employer_profile_id": 2,
        "title": "Python Intern",
        "description": "Backend team",
        "type": "internship",
        "location": "Cairo",
        "remote_status": "on_site",
        "eligibility": "CS",
        "required_skills": "Python, SQL",
        "application_instructions": "Apply online",
        "deadline": FUTURE,
        "status": "published",
        "published_at": datetime(2026, 12, 2, 12, 0),
        "created_at": None,
        "updated_at": None,
        "profile_employer_profile_id": 2,
        "organization_name": "Vodafone Egypt",
        "organization_description": "Telecom",
        "organization_industry": "Tech",
        "organization_location": "Cairo",
        "organization_website": "https://vodafone.example.com",
        "organization_size": "1000+",
        "contact_email": "hr@vodafone.example.com",
        "contact_phone": None,
    }

    class FakeCursor:
        def __init__(self):
            self.executed = []

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def execute(self, sql, params=None):
            self.executed.append((sql, params))

        def fetchall(self):
            return [row]

    class FakeConn:
        def __init__(self):
            self.cur = FakeCursor()

        def cursor(self):
            return self.cur

    conn = FakeConn()
    monkeypatch.setattr(opp_mod, "get_db", lambda: conn)

    results = Opportunity.search(q="python", employer="Vodafone", limit=10)
    assert len(results) == 1
    assert results[0]["opportunity"].title == "Python Intern"
    assert results[0]["organization"]["organization_name"] == "Vodafone Egypt"
    assert conn.cur.executed[0][1][-2:] == [10, 0]


# ---------- Search & detail routes ----------

def test_search_route_forwards_filters_sort_and_limit_10(client, monkeypatch):
    captured = {}

    def fake_search(**kwargs):
        captured.update(kwargs)
        return [{
            "opportunity": _sample_opp(),
            "organization": {"organization_name": "Brightworks"},
        }]

    monkeypatch.setattr(Opportunity, "search", staticmethod(fake_search))
    monkeypatch.setattr(OpportunitySearchRepository, "search", staticmethod(fake_search))

    resp = client.get(
        "/opportunities?q=software&employer=Brightworks&type=internship"
        "&location=Cairo&skill=Python&deadline=2027-01-31&sort=deadline&page=2"
    )
    assert resp.status_code == 200
    assert b"Software Engineering Intern" in resp.data
    assert b"Brightworks" in resp.data
    assert captured == {
        "q": "software",
        "employer": "Brightworks",
        "opp_type": "internship",
        "location": "Cairo",
        "skill": "Python",
        "deadline": "2027-01-31",
        "sort": "deadline",
        "limit": 10,
        "page": 2,
    }


def test_search_detail_handles_open_closed_and_missing_listings(client, monkeypatch):
    open_opp = _sample_opp(oid=1, status="published", deadline=FUTURE)
    closed_opp = _sample_opp(oid=2, status="closed", deadline=FUTURE)

    def fake_find_public(opp_id):
        if opp_id == 1:
            return {"opportunity": open_opp, "organization": {"organization_name": "Brightworks"}}
        if opp_id == 2:
            return {"opportunity": closed_opp, "organization": {"organization_name": "Brightworks"}}
        return None

    monkeypatch.setattr(Opportunity, "find_public", staticmethod(fake_find_public))
    monkeypatch.setattr(OpportunitySearchRepository, "find_public", staticmethod(fake_find_public))

    open_resp = client.get("/opportunities/1")
    assert open_resp.status_code == 200
    assert b"Sign in to apply" in open_resp.data

    closed_resp = client.get("/opportunities/2")
    assert closed_resp.status_code == 200
    assert b"This opportunity is closed" in closed_resp.data
    assert b"Applications closed" in closed_resp.data

    assert client.get("/opportunities/999").status_code == 404


# ---------- NFR-01 Seed & Benchmark Tooling Tests ----------

def test_perf_seed_plan_generates_100_employers_and_1000_opportunities():
    employers, opportunities = seed_perf_data.generate_seed_plan(today=date(2026, 12, 17))
    assert len(employers) == 100
    assert len(opportunities) == 1000
    assert len({e["email"] for e in employers}) == 100
    assert len({o["title"] for o in opportunities}) == 1000
    assert all(o["deadline"] >= date(2026, 12, 17) for o in opportunities)

    all_titles = " ".join(o["title"].lower() for o in opportunities)
    all_orgs = " ".join(e["organization_name"].lower() for e in employers)
    all_skills = " ".join(o["required_skills"].lower() for o in opportunities)
    for category, term, _ in search_perf_test.TEST_SEARCHES:
        if category == "title":
            assert term.lower() in all_titles
        elif category == "employer":
            assert term.lower() in all_orgs
        elif category == "skill":
            assert term.lower() in all_skills


def test_perf_runner_has_30_table3_searches_and_accurate_stats():
    assert len(search_perf_test.TEST_SEARCHES) == 30

    # 29 of 30 <= 2.0s (96.67%) -> PASS
    passing_rows = [
        {"status_code": 200, "elapsed_sec": 0.05 + (i * 0.001)} for i in range(29)
    ] + [{"status_code": 200, "elapsed_sec": 2.4}]
    pass_stats = search_perf_test.compute_stats(passing_rows)
    assert pass_stats["passed"] is True
    assert pass_stats["under_threshold"] == 29
    assert pass_stats["pct_under_threshold"] == pytest.approx(96.67, abs=0.01)
    assert pass_stats["min_sec"] == pytest.approx(0.05)
    assert pass_stats["max_sec"] == pytest.approx(2.4)
    assert pass_stats["p95_sec"] >= pass_stats["median_sec"]

    # 28 of 30 <= 2.0s (93.33%) -> FAIL
    failing_rows = [
        {"status_code": 200, "elapsed_sec": 0.05} for _ in range(28)
    ] + [{"status_code": 200, "elapsed_sec": 2.2}, {"status_code": 200, "elapsed_sec": 2.5}]
    fail_stats = search_perf_test.compute_stats(failing_rows)
    assert fail_stats["passed"] is False
    assert fail_stats["pct_under_threshold"] == pytest.approx(93.33, abs=0.01)
