"""Route tests for the controllers migrated to repositories in the bonus."""

import os
import sys
from datetime import date, datetime, timedelta

import pytest
from werkzeug.security import generate_password_hash

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from app.models.employer_profile import EmployerProfile  # noqa: E402
from app.models.opportunity import Opportunity  # noqa: E402
from app.models.report import Report  # noqa: E402
from app.repositories.employer_profile_repository import (  # noqa: E402
    EmployerProfileRepository,
)
from app.repositories.moderation_action_repository import (  # noqa: E402
    ModerationActionRepository,
)
from app.repositories.opportunity_repository import OpportunityRepository  # noqa: E402
from app.repositories.report_repository import ReportRepository  # noqa: E402
from conftest import TEST_PASSWORD, register_data, sign_in  # noqa: E402


def _add_user(fake_db, user_id, email, role):
    from app.models.user import User

    fake_db["users"][email] = User(
        user_id, email.split("@")[0].title(), email,
        generate_password_hash(TEST_PASSWORD), role, "active",
    )


def _listing(oid=4, pid=5, status="draft", **extra):
    values = {
        "opportunity_id": oid,
        "employer_profile_id": pid,
        "title": "Backend Intern",
        "description": "Work with our engineering team on APIs and tests.",
        "type": "internship",
        "location": "Cairo",
        "remote_status": "on_site",
        "eligibility": "3rd-year students",
        "required_skills": "Python, SQL",
        "application_instructions": "Apply through the portal.",
        "deadline": date.today() + timedelta(days=20),
        "status": status,
        "published_at": datetime(2026, 12, 1) if status == "published" else None,
    }
    values.update(extra)
    return Opportunity(**values)


@pytest.fixture
def employer_env(client, fake_db, monkeypatch):
    """Signed-in employer with in-memory repositories behind the routes."""
    _add_user(fake_db, 50, "boss@example.com", "employer")
    profile = EmployerProfile(5, 50, "Brightworks", verification_status="approved")
    listings = {}
    calls = {"create": [], "update": [], "publish": [], "status": []}

    monkeypatch.setattr(
        EmployerProfileRepository, "get_by_user_id", lambda self, uid: profile
    )
    monkeypatch.setattr(
        OpportunityRepository, "list_by_employer",
        lambda self, pid: [item for item in listings.values() if item.status != "archived"],
    )
    monkeypatch.setattr(
        OpportunityRepository, "list_archived_by_employer",
        lambda self, pid: [item for item in listings.values() if item.status == "archived"],
    )
    monkeypatch.setattr(
        OpportunityRepository, "get_by_id", lambda self, oid: listings.get(oid)
    )

    def create_draft(self, pid, title, **kwargs):
        calls["create"].append((pid, title, kwargs))
        oid = len(listings) + 1
        listings[oid] = _listing(oid, pid, title=title, **kwargs)
        return oid

    def update(self, listing, title, **kwargs):
        calls["update"].append((listing.opportunity_id, title))
        listing.title = title
        for key, value in kwargs.items():
            setattr(listing, key, value)

    def publish(self, listing):
        calls["publish"].append(listing.opportunity_id)
        listing.status = "published"

    def set_status(self, listing, status):
        calls["status"].append((listing.opportunity_id, status))
        listing.status = status

    monkeypatch.setattr(OpportunityRepository, "create_draft", create_draft)
    monkeypatch.setattr(OpportunityRepository, "update", update)
    monkeypatch.setattr(OpportunityRepository, "publish", publish)
    monkeypatch.setattr(OpportunityRepository, "set_status", set_status)

    sign_in(client, "boss@example.com")
    return {
        "client": client, "db": fake_db, "profile": profile,
        "listings": listings, "calls": calls,
    }


def test_employer_profile_routes_read_and_write_through_repository(
    employer_env, monkeypatch
):
    client = employer_env["client"]
    saved = []

    monkeypatch.setattr(
        EmployerProfileRepository, "update_by_user_id",
        lambda self, uid, name, *args, **kwargs: saved.append((uid, name)),
    )

    assert client.get("/employer/profile").status_code == 200
    assert b"Brightworks" in client.get("/employer/profile").data

    resp = client.post("/employer/profile", data={
        "organization_name": "New Brightworks",
        "description": (
            "We build software tools that help students learn about technology. "
            "Our team works with universities to offer practical training, "
            "mentorship and internships every year."
        ),
        "industry": "Software & Technology",
        "city": "Cairo", "country": "Egypt",
        "organization_type": "National",
        "contact_email": "hr@example.com",
        "contact_phone": "+20 100 000 0000",
        "website": "https://brightworks.example.com",
        "organization_size": "51-200",
    })
    assert resp.status_code == 302
    assert saved and saved[0][0] == 50 and saved[0][1] == "New Brightworks"


def test_listing_manager_and_draft_creation_use_repository(employer_env):
    client = employer_env["client"]

    assert b"Backend Intern" not in client.get("/employer/listings").data
    resp = client.post("/employer/listings/new", data={"title": "Backend Intern"})
    assert resp.status_code == 302

    assert employer_env["calls"]["create"][0][1] == "Backend Intern"
    manager = client.get("/employer/listings").data
    assert b"Backend Intern" in manager
    assert b"1" in manager  # published/draft counters are rendered


def test_close_listing_uses_repository(employer_env):
    client = employer_env["client"]
    employer_env["listings"][4] = _listing(status="published")

    resp = client.post("/employer/listings/4/close", follow_redirects=True)

    assert resp.status_code == 200
    assert b"Listing closed." in resp.data
    assert employer_env["calls"]["status"] == [(4, "closed")]
    assert employer_env["listings"][4].status == "closed"


@pytest.fixture
def report_env(client, fake_db, monkeypatch):
    _add_user(fake_db, 60, "student@example.com", "student")
    opp = _listing(oid=7, pid=5, status="published")
    bundle = {
        "opportunity": opp,
        "organization": {
            "user_id": 50, "organization_name": "Brightworks",
        },
    }
    created = []

    monkeypatch.setattr(
        OpportunityRepository, "find_public", lambda self, oid: bundle if oid == 7 else None
    )
    monkeypatch.setattr(
        ReportRepository, "has_open_report", lambda self, uid, oid: False
    )
    monkeypatch.setattr(
        ReportRepository, "create",
        lambda self, reporter_user_id, opportunity_id, reason, description=None: (
            created.append((reporter_user_id, opportunity_id, reason)) or 1
        ),
    )
    sign_in(client, "student@example.com")
    return {"client": client, "opp": opp, "created": created}


def test_report_form_and_submission_go_through_repositories(report_env):
    client = report_env["client"]

    assert client.get("/opportunities/7/report").status_code == 200
    resp = client.post("/opportunities/7/report", data={
        "reason": "suspicious_scam",
        "description": "This listing asks applicants to pay a training fee.",
    })
    assert resp.status_code == 302
    assert report_env["created"] == [(60, 7, "suspicious_scam")]


def test_duplicate_open_report_is_blocked_by_repository(report_env, monkeypatch):
    monkeypatch.setattr(
        ReportRepository, "has_open_report", lambda self, uid, oid: True
    )
    resp = report_env["client"].get(
        "/opportunities/7/report", follow_redirects=True
    )
    assert b"already have an open report" in resp.data
    assert report_env["created"] == []


@pytest.fixture
def admin_env(client, fake_db, monkeypatch):
    _add_user(fake_db, 70, "admin@example.com", "admin")
    report = Report(2, 60, 7, "other", "Fake listing", "open", datetime(2026, 12, 3))
    opp = _listing(oid=7, status="published")
    detail = {
        "report": report,
        "opportunity": opp,
        "organization": {
            "employer_profile_id": 5, "user_id": 50,
            "organization_name": "Brightworks", "industry": "Tech", "location": "Cairo",
        },
        "reporter": {"user_id": 60, "full_name": "Student", "email": "student@example.com"},
    }

    monkeypatch.setattr(
        ReportRepository, "list_open",
        lambda self: [{
            "report": report, "opportunity_title": opp.title,
            "opportunity_status": opp.status, "employer_name": "Brightworks",
            "employer_user_id": 50, "reporter_name": "Student",
            "reporter_email": "student@example.com",
        }],
    )
    monkeypatch.setattr(
        ReportRepository, "find_detail", lambda self, rid: detail if rid == 2 else None
    )
    monkeypatch.setattr(ModerationActionRepository, "list_recent", lambda self, types, limit=10: [])

    sign_in(client, "admin@example.com")
    return {"client": client, "detail": detail}


def test_moderation_queue_and_detail_use_repositories(admin_env):
    client = admin_env["client"]

    queue = client.get("/admin/reports")
    assert queue.status_code == 200
    assert b"Backend Intern" in queue.data

    detail = client.get("/admin/reports/2")
    assert detail.status_code == 200
    assert b"Fake listing" in detail.data
    assert client.get("/admin/reports/999").status_code == 404
