from datetime import datetime

import pytest
from werkzeug.security import generate_password_hash

from app.models.employer_profile import EmployerProfile
from app.models.moderation_action import ModerationAction
from app.models.user import User
from conftest import TEST_PASSWORD, make_app, register_data, sign_in


@pytest.fixture
def admin_db(fake_db, monkeypatch):
    fake_db["users"]["admin@icp.edu"] = User(
        100, "Admin User", "admin@icp.edu", generate_password_hash(TEST_PASSWORD), "admin", "active")
    fake_db["profiles_by_id"] = {}
    fake_db["actions"] = []

    def register(full_name, email, password, role):
        uid = sum(1 for u in fake_db["users"].values() if u.role != "admin") + 1
        fake_db["users"][email.lower()] = User(uid, full_name, email.lower(),
                                               generate_password_hash(password), role, "active")
        return uid

    def add_employer(user_id, name, status="pending"):
        profile = EmployerProfile(len(fake_db["profiles_by_id"]) + 1, user_id, name,
                                  industry="Software", location="Cairo",
                                  verification_status=status,
                                  created_at=datetime(2026, 12, 1))
        fake_db["profiles_by_id"][profile.employer_profile_id] = profile
        return profile

    def list_pending():
        rows = []
        for p in fake_db["profiles_by_id"].values():
            if p.verification_status == "pending":
                user = next(u for u in fake_db["users"].values() if u.user_id == p.user_id)
                rows.append({**p.__dict__, "contact_name": user.full_name,
                             "account_email": user.email})
        return rows

    def set_verification(profile_id, status):
        fake_db["profiles_by_id"][profile_id].verification_status = status

    def list_accounts(search=""):
        return [u.__dict__ for u in fake_db["users"].values()
                if search.lower() in (u.full_name + u.email).lower()]

    def set_status(user_id, status):
        next(u for u in fake_db["users"].values() if u.user_id == user_id).account_status = status

    def record(admin_id, action_type, target_user_id=None, opportunity_id=None,
               report_id=None, action_note=None):
        fake_db["actions"].append({"admin_id": admin_id, "action_type": action_type,
                                   "target_user_id": target_user_id, "action_note": action_note,
                                   "created_at": datetime(2026, 12, 3, 12, 0)})
        return len(fake_db["actions"])

    def list_recent(action_types, limit=10):
        users = {u.user_id: u for u in fake_db["users"].values()}
        return [{**a, "admin_name": users[a["admin_id"]].full_name,
                 "target_name": users[a["target_user_id"]].full_name}
                for a in reversed(fake_db["actions"]) if a["action_type"] in action_types][:limit]

    monkeypatch.setattr(EmployerProfile, "list_pending", staticmethod(list_pending))
    monkeypatch.setattr(EmployerProfile, "find_by_id",
                        staticmethod(lambda pid: fake_db["profiles_by_id"].get(pid)))
    monkeypatch.setattr(EmployerProfile, "set_verification", staticmethod(set_verification))
    monkeypatch.setattr(User, "register", staticmethod(register))
    monkeypatch.setattr(User, "list_accounts", staticmethod(list_accounts))
    monkeypatch.setattr(User, "set_status", staticmethod(set_status))
    monkeypatch.setattr(ModerationAction, "record", staticmethod(record))
    monkeypatch.setattr(ModerationAction, "list_recent", staticmethod(list_recent))
    fake_db["add_employer"] = add_employer
    return fake_db


@pytest.fixture
def admin_client(admin_db):
    client = make_app().test_client()
    client.post("/register", data=register_data())
    client.post("/register", data=register_data(email="hr@co.com", role="employer",
                                                organization_name="Brightworks"))
    admin_db["add_employer"](2, "Brightworks")
    sign_in(client, "admin@icp.edu")
    return client


def test_admin_home_opens_pending_employers(admin_client):
    resp = admin_client.get("/home", follow_redirects=True)
    assert b"Pending employer accounts" in resp.data and b"Brightworks" in resp.data


def test_approve_employer_records_and_notifies(admin_client, admin_db):
    resp = admin_client.post("/admin/employers/1/approve", follow_redirects=True)
    assert b"Brightworks was approved." in resp.data
    assert admin_db["profiles_by_id"][1].verification_status == "approved"
    assert admin_db["actions"][0]["action_type"] == "approve_employer"
    assert admin_db["actions"][0]["admin_id"] == 100
    note = admin_db["notifications"][1]
    assert note.user_id == 2 and note.notification_type == "employer_approved"
    assert b"No pending employers" in resp.data and b"Approved employer" in resp.data


def test_reject_employer_keeps_reason(admin_client, admin_db):
    admin_client.post("/admin/employers/1/reject", data={"note": "Website missing"})
    assert admin_db["profiles_by_id"][1].verification_status == "rejected"
    assert admin_db["actions"][0]["action_note"] == "Website missing"
    assert admin_db["notifications"][1].notification_type == "employer_rejected"


def test_decision_only_once(admin_client, admin_db):
    admin_client.post("/admin/employers/1/approve")
    resp = admin_client.post("/admin/employers/1/reject", follow_redirects=True)
    assert b"already approved" in resp.data
    assert admin_db["profiles_by_id"][1].verification_status == "approved"
    assert len(admin_db["actions"]) == 1


@pytest.mark.parametrize("path", ["/admin/employers/99/approve", "/admin/employers/1/delete"])
def test_unknown_employer_or_decision(admin_client, path):
    assert admin_client.post(path).status_code == 404


def test_suspend_and_reactivate_account(admin_client, admin_db):
    resp = admin_client.post("/admin/accounts/1/suspend", follow_redirects=True)
    assert b"Sara Ali is now suspended." in resp.data
    assert admin_db["users"]["sara@example.com"].account_status == "suspended"
    admin_client.post("/admin/accounts/1/reactivate")
    assert admin_db["users"]["sara@example.com"].account_status == "active"
    assert [a["action_type"] for a in admin_db["actions"]] == ["suspend", "reactivate"]


def test_suspended_user_cannot_log_in(admin_client, admin_db):
    admin_client.post("/admin/accounts/1/suspend")
    other = make_app().test_client()
    resp = sign_in(other, "sara@example.com")
    assert resp.status_code == 403 and b"suspended" in resp.data


def test_suspended_employer_loses_session_immediately(admin_db):
    employer = make_app().test_client()
    employer.post("/register", data=register_data(email="hr@co.com", role="employer",
                                                  organization_name="Co"))
    sign_in(employer, "hr@co.com")
    admin = make_app().test_client()
    sign_in(admin, "admin@icp.edu")
    admin.post("/admin/accounts/1/suspend")
    resp = employer.get("/employer/listings")
    assert resp.status_code == 302 and "/login" in resp.headers["Location"]


def test_admin_cannot_suspend_admin(admin_client, admin_db):
    resp = admin_client.post("/admin/accounts/100/suspend", follow_redirects=True)
    assert b"cannot be suspended" in resp.data
    assert admin_db["users"]["admin@icp.edu"].account_status == "active"


def test_no_double_suspend(admin_client, admin_db):
    admin_client.post("/admin/accounts/1/suspend")
    resp = admin_client.post("/admin/accounts/1/suspend", follow_redirects=True)
    assert b"already suspended" in resp.data and len(admin_db["actions"]) == 1


def test_account_search(admin_client):
    page = admin_client.get("/admin/accounts?q=sara%40example").data
    assert b"sara@example.com" in page and b"hr@co.com" not in page


@pytest.mark.parametrize("email", ["sara@example.com", "hr@co.com"])
@pytest.mark.parametrize("method,path", [("get", "/admin/employers"),
                                         ("post", "/admin/employers/1/approve"),
                                         ("get", "/admin/accounts"),
                                         ("post", "/admin/accounts/1/suspend")])
def test_only_admin_reaches_admin_pages(admin_db, email, method, path):
    client = make_app().test_client()
    client.post("/register", data=register_data())
    client.post("/register", data=register_data(email="hr@co.com", role="employer",
                                                organization_name="Co"))
    admin_db["add_employer"](2, "Co")
    sign_in(client, email)
    assert getattr(client, method)(path).status_code == 403
    assert admin_db["profiles_by_id"][1].verification_status == "pending"
    assert admin_db["users"]["sara@example.com"].account_status == "active"
