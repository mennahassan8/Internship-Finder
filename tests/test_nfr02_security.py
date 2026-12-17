import re
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

import pytest
from flask import Flask
from flask.sessions import SecureCookieSessionInterface
from werkzeug.security import check_password_hash, generate_password_hash

from app.models.application import Application
from app.models.cv import CV
from app.models.employer_profile import EmployerProfile
from app.models.opportunity import Opportunity
from app.models.user import User
from conftest import make_app, register_data, sign_in, TEST_PASSWORD

STUDENT_PAGES = [
    ("get", "/student/dashboard"), ("get", "/student/profile"), ("post", "/student/profile"),
    ("get", "/student/cv"), ("get", "/student/applications"),
    ("get", "/student/applications/1"), ("get", "/student/applications/apply/1"),
    ("post", "/applications"),
]
EMPLOYER_PAGES = [
    ("get", "/employer/profile"), ("post", "/employer/profile"), ("get", "/employer/listings"),
    ("get", "/employer/listings/new"), ("post", "/employer/listings/new"),
    ("get", "/employer/listings/1/edit"), ("post", "/employer/listings/1/edit"),
    ("post", "/employer/listings/1/publish"), ("post", "/employer/listings/1/close"),
    ("post", "/employer/listings/1/archive"),
]
ADMIN_PAGES = [
    ("get", "/admin/employers"), ("post", "/admin/employers/1/approve"),
    ("post", "/admin/employers/1/reject"), ("get", "/admin/accounts"),
    ("post", "/admin/accounts/1/suspend"), ("post", "/admin/accounts/1/reactivate"),
]
SIGNED_IN_PAGES = [
    ("get", "/home"), ("get", "/student/cv/1/download"), ("get", "/notifications/"), ("post", "/notifications/1/read"),
    ("post", "/notifications/read-all"),
]
FORBIDDEN = {
    "student": EMPLOYER_PAGES + ADMIN_PAGES,
    "employer": STUDENT_PAGES + ADMIN_PAGES,
    "admin": STUDENT_PAGES + EMPLOYER_PAGES,
}
EMAILS = {"student": "sara@example.com", "employer": "hr@co.com", "admin": "admin@icp.edu"}


@pytest.fixture
def accounts(fake_db):
    app = make_app()
    setup = app.test_client()
    setup.post("/register", data=register_data())
    setup.post("/register", data=register_data(email="hr@co.com", role="employer",
                                               organization_name="Co", full_name="Hana HR"))
    setup.post("/register", data=register_data(email="omar@example.com", full_name="Omar Khaled"))
    fake_db["users"]["admin@icp.edu"] = User(
        100, "Admin User", "admin@icp.edu", generate_password_hash(TEST_PASSWORD), "admin", "active")
    return app


def signed_in(app, role):
    client = app.test_client()
    sign_in(client, EMAILS[role])
    return client


@pytest.mark.parametrize("method,path", STUDENT_PAGES + EMPLOYER_PAGES + ADMIN_PAGES + SIGNED_IN_PAGES)
def test_guest_is_denied_everywhere(accounts, method, path):
    resp = getattr(accounts.test_client(), method)(path)
    assert resp.status_code == 302 and "/login" in resp.headers["Location"]


@pytest.mark.parametrize("role,method,path",
                         [(role, m, p) for role, pages in FORBIDDEN.items() for m, p in pages])
def test_wrong_role_is_denied_without_data(accounts, role, method, path):
    resp = getattr(signed_in(accounts, role), method)(path)
    assert resp.status_code == 403
    assert b"You don't have access to this page" in resp.data
    for secret in (b"sara@example.com", b"hr@co.com", b"Pending employer accounts",
                   b"Manage account status"):
        assert secret not in resp.data


def test_student_cannot_publish(accounts):
    assert signed_in(accounts, "student").post("/employer/listings/1/publish").status_code == 403


def test_employer_cannot_touch_another_employers_listing(accounts, monkeypatch):
    profiles = {2: SimpleNamespace(employer_profile_id=20, is_approved=lambda: True)}
    listing = SimpleNamespace(opportunity_id=1, employer_profile_id=99, status="draft",
                              is_editable=lambda: True)
    monkeypatch.setattr(EmployerProfile, "find_by_user_id", staticmethod(profiles.get))
    monkeypatch.setattr(Opportunity, "find_by_id", staticmethod(lambda oid: listing))
    client = signed_in(accounts, "employer")
    for method, path in [("get", "/employer/listings/1/edit"), ("post", "/employer/listings/1/edit"),
                         ("post", "/employer/listings/1/publish"),
                         ("post", "/employer/listings/1/close"),
                         ("post", "/employer/listings/1/archive")]:
        assert getattr(client, method)(path).status_code == 404
    assert listing.status == "draft"


def add_sara_cv(fake_db):
    owner_profile = fake_db["profiles"][1].student_profile_id
    fake_db["cvs"][1] = CV(cv_id=1, student_profile_id=owner_profile, file_name="sara.pdf",
                           file_type="pdf", file_size_bytes=10, storage_reference="cv/1/1.pdf",
                           is_active=True, uploaded_at=datetime(2026, 12, 1))
    return owner_profile


@pytest.mark.parametrize("role", ["employer", "admin"])
def test_cv_is_private_to_owner_and_applied_employers(accounts, fake_db, monkeypatch, role):
    add_sara_cv(fake_db)
    monkeypatch.setattr(EmployerProfile, "find_by_user_id", staticmethod(lambda uid: None))
    resp = signed_in(accounts, role).get("/student/cv/1/download")
    assert resp.status_code == 403 and b"%PDF" not in resp.data


def test_student_cannot_open_another_students_application_or_cv(accounts, fake_db):
    owner_profile = add_sara_cv(fake_db)
    fake_db["applications"][1] = Application(application_id=1, student_profile_id=owner_profile,
                                             opportunity_id=1, cv_id=1, cover_message=None,
                                             current_status="submitted",
                                             submitted_at=datetime(2026, 12, 1))
    client = accounts.test_client()
    sign_in(client, "omar@example.com")
    assert client.get("/student/applications/1").status_code == 404
    resp = client.get("/student/cv/1/download")
    assert resp.status_code == 403 and b"%PDF" not in resp.data


def test_user_cannot_read_or_change_another_users_notification(accounts, fake_db):
    with accounts.app_context():
        from app.services.notification_service import notify
        notify(1, "application_status", "Private update for Sara")
    client = accounts.test_client()
    sign_in(client, "omar@example.com")
    assert b"Private update for Sara" not in client.get("/notifications/").data
    assert client.post("/notifications/1/read").status_code == 404
    assert fake_db["notifications"][1].read_at is None


def test_forged_session_cookie_is_rejected(accounts):
    attacker = Flask("attacker")
    attacker.secret_key = "attacker-guess"
    forged = SecureCookieSessionInterface().get_signing_serializer(attacker).dumps(
        {"user_id": 100, "role": "admin", "full_name": "Admin User"})
    client = accounts.test_client()
    client.set_cookie("session", forged)
    resp = client.get("/admin/accounts")
    assert resp.status_code == 302 and "/login" in resp.headers["Location"]


def test_registered_passwords_are_stored_hashed(accounts, fake_db):
    for user in fake_db["users"].values():
        assert user.password_hash != TEST_PASSWORD
        assert user.password_hash.startswith("scrypt:")
        assert check_password_hash(user.password_hash, TEST_PASSWORD)


def test_seed_file_has_no_plain_text_passwords():
    seed = (Path(__file__).parents[1] / "src" / "database" / "seed.sql").read_text()
    assert "Password123" not in seed
    hashes = re.findall(r"'(scrypt:[^']+)'", seed)
    assert len(hashes) >= 6
    assert all(check_password_hash(h, "Password123") for h in hashes)
