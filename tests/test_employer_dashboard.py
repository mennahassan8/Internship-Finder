"""Tests for FR-32 employer dashboard statistics (repository + service + route)."""

import os
import sys

import pytest
from werkzeug.security import generate_password_hash

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from app.models.application import STATUSES as APPLICATION_STATUSES  # noqa: E402
from app.models.employer_profile import EmployerProfile  # noqa: E402
from app.repositories.opportunity_repository import OpportunityRepository  # noqa: E402
from app.services.employer_dashboard_service import get_employer_dashboard_stats  # noqa: E402
from conftest import TEST_PASSWORD, sign_in  # noqa: E402
from test_base_repository import FakeConnection  # noqa: E402


def _add_user(fake_db, user_id, email, role):
    from app.models.user import User

    fake_db["users"][email] = User(
        user_id, email.split("@")[0].title(), email,
        generate_password_hash(TEST_PASSWORD), role, "active",
    )


# ---------- repository unit tests (fake connection, no MySQL) ----------

def test_count_applications_per_listing_returns_counts_and_keeps_zero_rows():
    conn = FakeConnection(rows=[
        {"opportunity_id": 10, "title": "Backend Intern", "application_count": 3},
        {"opportunity_id": 11, "title": "Data Intern", "application_count": 0},
    ])
    repo = OpportunityRepository(conn)

    result = repo.count_applications_per_listing(5)

    assert result == [
        {"opportunity_id": 10, "title": "Backend Intern", "application_count": 3},
        {"opportunity_id": 11, "title": "Data Intern", "application_count": 0},
    ]
    sql, params = conn.cursors[0].calls[0]
    # Scoped to this employer and uses LEFT JOIN so zero-application listings remain.
    assert "WHERE o.employer_profile_id = %s" in sql
    assert "LEFT JOIN applications a ON a.opportunity_id = o.opportunity_id" in sql
    assert "COUNT(a.application_id)" in sql
    assert params == (5,)
    assert conn.commits == 0  # read-only aggregate


def test_count_applications_per_listing_for_employer_with_no_listings():
    repo = OpportunityRepository(FakeConnection(rows=[]))

    assert repo.count_applications_per_listing(99) == []


def test_count_applications_by_status_zero_fills_all_real_statuses():
    # Only two real statuses have rows; others must still appear with 0.
    conn = FakeConnection(rows=[
        {"status": "submitted", "application_count": 2},
        {"status": "accepted", "application_count": 1},
        {"status": None, "application_count": 0},  # NULL = listing with no applications
    ])
    repo = OpportunityRepository(conn)

    counts = repo.count_applications_by_status(5)

    # Every real application status is present.
    assert list(counts.keys()) == list(APPLICATION_STATUSES)
    assert counts["submitted"] == 2
    assert counts["accepted"] == 1
    assert counts["under_review"] == 0
    assert counts["shortlisted"] == 0
    assert counts["rejected"] == 0
    sql, params = conn.cursors[0].calls[0]
    assert "WHERE o.employer_profile_id = %s" in sql
    assert "GROUP BY a.current_status" in sql
    assert params == (5,)


def test_count_applications_by_status_no_listings_returns_all_zero():
    repo = OpportunityRepository(FakeConnection(rows=[]))

    counts = repo.count_applications_by_status(77)

    assert counts == {status: 0 for status in APPLICATION_STATUSES}


# ---------- service unit test (combines the two aggregates) ----------

class _FakeDashboardRepo:
    def __init__(self):
        self.per_listing_calls = []
        self.by_status_calls = []

    def count_applications_per_listing(self, employer_profile_id):
        self.per_listing_calls.append(employer_profile_id)
        return [
            {"opportunity_id": 10, "title": "Backend Intern", "application_count": 3},
            {"opportunity_id": 11, "title": "Data Intern", "application_count": 0},
        ]

    def count_applications_by_status(self, employer_profile_id):
        self.by_status_calls.append(employer_profile_id)
        return {
            "submitted": 2, "under_review": 0, "shortlisted": 0,
            "accepted": 1, "rejected": 0,
        }


def test_dashboard_service_combines_repo_results():
    repo = _FakeDashboardRepo()

    stats = get_employer_dashboard_stats(5, repo=repo)

    assert repo.per_listing_calls == [5]
    assert repo.by_status_calls == [5]
    assert stats["total_listings"] == 2
    assert stats["total_applications"] == 3
    assert stats["per_listing"][1]["application_count"] == 0
    labels = [row["label"] for row in stats["status_rows"]]
    assert "Submitted" in labels and "Accepted" in labels
    by_status = {row["status"]: row["application_count"] for row in stats["status_rows"]}
    assert by_status["submitted"] == 2
    assert by_status["accepted"] == 1
    assert by_status["rejected"] == 0


# ---------- route tests (app.test_client / fixtures, no real DB) ----------

@pytest.fixture
def dashboard_env(client, fake_db, monkeypatch):
    """Two employers so we can prove employer A cannot see employer B's data."""
    _add_user(fake_db, 50, "alice@example.com", "employer")
    _add_user(fake_db, 51, "bob@example.com", "employer")
    _add_user(fake_db, 60, "stud@example.com", "student")

    profiles = {
        50: EmployerProfile(5, 50, "Alice Co", verification_status="approved"),
        51: EmployerProfile(6, 51, "Bob Co", verification_status="approved"),
    }
    per_listing = {
        5: [{"opportunity_id": 10, "title": "Alice Role", "application_count": 4}],
        6: [{"opportunity_id": 20, "title": "Bob Role", "application_count": 9}],
    }
    by_status = {
        5: {"submitted": 4, "under_review": 0, "shortlisted": 0, "accepted": 0, "rejected": 0},
        6: {"submitted": 1, "under_review": 2, "shortlisted": 3, "accepted": 2, "rejected": 1},
    }
    calls = {"per_listing": [], "by_status": []}

    monkeypatch.setattr(
        "app.controllers.employer.employer_profile_controller.EmployerProfileRepository.get_by_user_id",
        lambda self, uid: profiles.get(uid),
    )
    monkeypatch.setattr(
        OpportunityRepository, "count_applications_per_listing",
        lambda self, pid: calls["per_listing"].append(pid) or per_listing.get(pid, []),
    )
    monkeypatch.setattr(
        OpportunityRepository, "count_applications_by_status",
        lambda self, pid: calls["by_status"].append(pid) or by_status.get(pid, {
            s: 0 for s in APPLICATION_STATUSES
        }),
    )

    return {"client": client, "calls": calls, "profiles": profiles}


def test_employer_sees_own_dashboard_stats(dashboard_env):
    client = dashboard_env["client"]
    sign_in(client, "alice@example.com")

    resp = client.get("/employer/dashboard")

    assert resp.status_code == 200
    body = resp.data
    assert b"Alice Role" in body
    assert b"4" in body
    assert b"Submitted" in body
    # Only Alice's profile id was queried.
    assert dashboard_env["calls"]["per_listing"] == [5]
    assert dashboard_env["calls"]["by_status"] == [5]


def test_employer_cannot_see_other_employers_data(dashboard_env):
    client = dashboard_env["client"]
    sign_in(client, "alice@example.com")

    body = client.get("/employer/dashboard").data

    assert b"Alice Role" in body
    assert b"Bob Role" not in body
    # Bob's counts (9 / his status breakdown) must not be shown.
    assert b"Bob Co" not in body
    assert dashboard_env["calls"]["per_listing"] == [5]


def test_employer_with_no_listings_sees_empty_state(client, fake_db, monkeypatch):
    _add_user(fake_db, 70, "empty@example.com", "employer")
    profile = EmployerProfile(9, 70, "Empty Co", verification_status="approved")
    monkeypatch.setattr(
        "app.controllers.employer.employer_profile_controller.EmployerProfileRepository.get_by_user_id",
        lambda self, uid: profile,
    )
    monkeypatch.setattr(
        OpportunityRepository, "count_applications_per_listing", lambda self, pid: []
    )
    monkeypatch.setattr(
        OpportunityRepository, "count_applications_by_status",
        lambda self, pid: {s: 0 for s in APPLICATION_STATUSES},
    )
    sign_in(client, "empty@example.com")

    resp = client.get("/employer/dashboard")

    assert resp.status_code == 200
    assert b"No listings yet" in resp.data
    # Status table still renders every real status with zero.
    assert b"Submitted" in resp.data
    assert b"0" in resp.data


def test_dashboard_rejects_anonymous_and_student(dashboard_env):
    client = dashboard_env["client"]

    # Anonymous -> redirected to login (same as other employer pages).
    anon = client.get("/employer/dashboard")
    assert anon.status_code == 302
    assert "/login" in anon.headers["Location"]

    # Student -> forbidden by role_required.
    sign_in(client, "stud@example.com")
    student = client.get("/employer/dashboard")
    assert student.status_code == 403
