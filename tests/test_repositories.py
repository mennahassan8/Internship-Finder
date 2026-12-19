from datetime import date, datetime, timedelta

import pymysql
import pytest

from app.models.saved_opportunity import DuplicateSavedOpportunityError
from app.repositories import opportunity_search_repository as search_repo_mod
from app.repositories import saved_opportunity_repository as saved_repo_mod
from app.repositories.opportunity_search_repository import (
    DEFAULT_SEARCH_LIMIT, OpportunitySearchRepository,
)
from app.repositories.saved_opportunity_repository import SavedOpportunityRepository

FUTURE = date.today() + timedelta(days=20)


class _FakeCursor:
    def __init__(self, rows=None, raise_integrity=False, rowcount=1, lastrowid=1):
        self.rows = rows or []
        self.raise_integrity = raise_integrity
        self.rowcount = rowcount
        self.lastrowid = lastrowid
        self.executed = []

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def execute(self, sql, params=None):
        self.executed.append((sql, params))
        if self.raise_integrity:
            raise pymysql.err.IntegrityError(1062, "Duplicate entry")

    def fetchall(self):
        return list(self.rows)

    def fetchone(self):
        return self.rows[0] if self.rows else None


class _FakeConn:
    def __init__(self, cursor_obj):
        self.cursor_obj = cursor_obj
        self.committed = False
        self.rolled_back = False

    def cursor(self):
        return self.cursor_obj

    def commit(self):
        self.committed = True

    def rollback(self):
        self.rolled_back = True


def _sample_row(opp_id=7, title="Python Intern", org_name="Brightworks"):
    return {
        "opportunity_id": opp_id,
        "employer_profile_id": 2,
        "title": title,
        "description": "Backend role",
        "type": "internship",
        "location": "Cairo",
        "remote_status": "hybrid",
        "eligibility": "CS students",
        "required_skills": "Python, SQL",
        "application_instructions": "Apply online",
        "deadline": FUTURE,
        "status": "published",
        "published_at": datetime(2026, 12, 1, 10, 0),
        "created_at": None,
        "updated_at": None,
        "profile_employer_profile_id": 2,
        "organization_user_id": 10,
        "organization_name": org_name,
        "organization_description": "Software company",
        "organization_industry": "Technology",
        "organization_location": "Cairo",
        "organization_website": None,
        "organization_size": "51-200",
        "contact_email": "hr@brightworks.com",
        "contact_phone": None,
    }


def test_search_repository_build_query_and_search(monkeypatch):
    sql, params = OpportunitySearchRepository.build_search_query(
        q="python", location="Remote", sort="deadline", limit=10, page=2
    )
    assert "o.status = 'published'" in sql
    assert "o.remote_status = 'remote'" in sql
    assert params[-2:] == [DEFAULT_SEARCH_LIMIT, 10]

    conn = _FakeConn(_FakeCursor(rows=[_sample_row()]))
    monkeypatch.setattr(search_repo_mod, "get_db", lambda: conn)
    results = OpportunitySearchRepository.search(q="python")
    assert len(results) == 1
    assert results[0]["opportunity"].title == "Python Intern"
    assert results[0]["organization"]["organization_name"] == "Brightworks"


def test_search_repository_find_public_and_list_published(monkeypatch):
    conn = _FakeConn(_FakeCursor(rows=[_sample_row(opp_id=9, title="Data Intern")]))
    monkeypatch.setattr(search_repo_mod, "get_db", lambda: conn)

    bundle = OpportunitySearchRepository.find_public(9)
    assert bundle is not None
    assert bundle["opportunity"].opportunity_id == 9

    listed = OpportunitySearchRepository.list_published()
    assert len(listed) == 1
    assert listed[0]["opportunity"].title == "Data Intern"


def test_saved_repository_crud_and_duplicate_handling(monkeypatch):
    # exists()
    exists_conn = _FakeConn(_FakeCursor(rows=[{"1": 1}]))
    monkeypatch.setattr(saved_repo_mod, "get_db", lambda: exists_conn)
    assert SavedOpportunityRepository.exists(1, 7) is True

    # save() success
    ok_conn = _FakeConn(_FakeCursor(lastrowid=15))
    monkeypatch.setattr(saved_repo_mod, "get_db", lambda: ok_conn)
    assert SavedOpportunityRepository.save(1, 7) == 15
    assert ok_conn.committed is True

    # save() duplicate integrity error
    dup_conn = _FakeConn(_FakeCursor(raise_integrity=True))
    monkeypatch.setattr(saved_repo_mod, "get_db", lambda: dup_conn)
    with pytest.raises(DuplicateSavedOpportunityError):
        SavedOpportunityRepository.save(1, 7)
    assert dup_conn.rolled_back is True

    # remove()
    rm_conn = _FakeConn(_FakeCursor(rowcount=1))
    monkeypatch.setattr(saved_repo_mod, "get_db", lambda: rm_conn)
    assert SavedOpportunityRepository.remove(15, 1) is True
    assert rm_conn.committed is True

    # saved_map()
    map_conn = _FakeConn(_FakeCursor(rows=[{"saved_opportunity_id": 15, "opportunity_id": 7}]))
    monkeypatch.setattr(saved_repo_mod, "get_db", lambda: map_conn)
    assert SavedOpportunityRepository.saved_map(1) == {7: 15}

    # list_by_student()
    saved_row = {
        "saved_opportunity_id": 15,
        "student_profile_id": 1,
        "opportunity_id": 7,
        "saved_at": datetime(2026, 12, 10, 12, 0),
        "opp_id": 7,
        "employer_profile_id": 2,
        "title": "Python Intern",
        "description": "Backend",
        "type": "internship",
        "location": "Cairo",
        "remote_status": "hybrid",
        "eligibility": "CS",
        "required_skills": "Python",
        "application_instructions": "Apply",
        "deadline": FUTURE,
        "status": "published",
        "published_at": datetime(2026, 12, 1, 10, 0),
        "created_at": None,
        "updated_at": None,
        "organization_name": "Brightworks",
    }
    list_conn = _FakeConn(_FakeCursor(rows=[saved_row]))
    monkeypatch.setattr(saved_repo_mod, "get_db", lambda: list_conn)
    items = SavedOpportunityRepository.list_by_student(1)
    assert len(items) == 1
    assert items[0]["title"] == "Python Intern"
    assert items[0]["is_available"] is True
