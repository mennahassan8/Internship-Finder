from datetime import date, datetime, timedelta

import pytest

from app.models.employer_profile import EmployerProfile
from app.models.opportunity import Opportunity
from app.models.saved_opportunity import (DuplicateSavedOpportunityError,
                                        SavedOpportunity)
from app.models.user import User
from app.repositories.opportunity_search_repository import OpportunitySearchRepository
from conftest import make_app, register_data, sign_in

FUTURE = date.today() + timedelta(days=30)
PAST = date.today() - timedelta(days=2)


@pytest.fixture
def opp_store(monkeypatch):
    employers = {}
    opportunities = {}

    def emp_find_by_user_id(user_id):
        return employers.get(user_id)

    def emp_find_by_id(employer_profile_id):
        return next(
            (e for e in employers.values() if e.employer_profile_id == employer_profile_id),
            None,
        )

    def opp_find_by_id(opportunity_id):
        return opportunities.get(opportunity_id)

    def opp_find_public(opportunity_id):
        opp = opportunities.get(opportunity_id)
        if opp is None or opp.status in ("draft", "archived", "hidden"):
            return None
        emp = emp_find_by_id(opp.employer_profile_id)
        return {
            "opportunity": opp,
            "organization": {
                "employer_profile_id": emp.employer_profile_id if emp else None,
                "organization_name": emp.organization_name if emp else "Brightworks",
                "industry": "Technology",
                "location": "Cairo, Egypt",
            },
        }

    def opp_search(**kwargs):
        out = []
        for opp in opportunities.values():
            if opp.is_open():
                emp = emp_find_by_id(opp.employer_profile_id)
                out.append({
                    "opportunity": opp,
                    "organization": {
                        "employer_profile_id": emp.employer_profile_id if emp else None,
                        "organization_name": emp.organization_name if emp else "Brightworks",
                    },
                })
        return out

    monkeypatch.setattr(EmployerProfile, "find_by_user_id", staticmethod(emp_find_by_user_id))
    monkeypatch.setattr(EmployerProfile, "find_by_id", staticmethod(emp_find_by_id))
    monkeypatch.setattr(Opportunity, "find_by_id", staticmethod(opp_find_by_id))
    monkeypatch.setattr(Opportunity, "find_public", staticmethod(opp_find_public))
    monkeypatch.setattr(Opportunity, "search", staticmethod(opp_search))
    monkeypatch.setattr(OpportunitySearchRepository, "find_public", staticmethod(opp_find_public))
    monkeypatch.setattr(OpportunitySearchRepository, "search", staticmethod(opp_search))
    return {"employers": employers, "opportunities": opportunities}


def _seed_opp(fake_db, opp_store, email="hr@brightworks.com",
              org_name="Brightworks", status="published", deadline=FUTURE,
              title="Software Engineering Intern"):
    if email.lower() not in fake_db["users"]:
        User.register(f"{org_name} HR", email.lower(), "secret123", "employer")
    user = fake_db["users"][email.lower()]
    if user.user_id not in opp_store["employers"]:
        pid = len(opp_store["employers"]) + 1
        opp_store["employers"][user.user_id] = EmployerProfile(
            employer_profile_id=pid,
            user_id=user.user_id,
            organization_name=org_name,
            verification_status="approved",
        )
    emp = opp_store["employers"][user.user_id]
    oid = max(opp_store["opportunities"], default=0) + 1
    opp = Opportunity(
        opportunity_id=oid,
        employer_profile_id=emp.employer_profile_id,
        title=title,
        description="Build features with senior engineers.",
        type="internship",
        location="Cairo, Egypt",
        remote_status="hybrid",
        eligibility="3rd- or 4th-year CS students.",
        required_skills="Python, SQL",
        application_instructions="Submit your CV through ICP.",
        deadline=deadline,
        status=status,
        published_at=datetime.now() if status == "published" else None,
    )
    opp_store["opportunities"][oid] = opp
    return opp


# ---------- Access control & authentication ----------

def test_unauthenticated_users_cannot_save_or_manage_opportunities(client, fake_db, opp_store):
    opp = _seed_opp(fake_db, opp_store)

    resp_list = client.get("/student/saved")
    assert resp_list.status_code == 302 and "/login" in resp_list.headers["Location"]

    resp_save = client.post(f"/student/saved/{opp.opportunity_id}")
    assert resp_save.status_code == 302 and "/login" in resp_save.headers["Location"]

    resp_save_form = client.post("/student/saved", data={"opportunity_id": opp.opportunity_id})
    assert resp_save_form.status_code == 302 and "/login" in resp_save_form.headers["Location"]

    resp_remove = client.post("/student/saved/1/remove")
    assert resp_remove.status_code == 302 and "/login" in resp_remove.headers["Location"]

    assert fake_db["saved_opportunities"] == {}


def test_employer_cannot_save_or_manage_saved_opportunities(client, fake_db, opp_store):
    opp = _seed_opp(fake_db, opp_store)
    client.post(
        "/register",
        data=register_data(email="emp@co.com", role="employer", organization_name="Co"),
    )
    sign_in(client, "emp@co.com")

    assert client.get("/student/saved").status_code == 403
    assert client.post(f"/student/saved/{opp.opportunity_id}").status_code == 403
    assert client.post("/student/saved", data={"opportunity_id": opp.opportunity_id}).status_code == 403
    assert client.post("/student/saved/1/remove").status_code == 403
    assert fake_db["saved_opportunities"] == {}


def test_suspended_student_cannot_save_or_manage_opportunities(student_client, fake_db, opp_store):
    opp = _seed_opp(fake_db, opp_store)
    fake_db["users"]["sara@example.com"].account_status = "suspended"

    resp = student_client.get("/student/saved")
    assert resp.status_code == 302 and "/login" in resp.headers["Location"]

    resp_post = student_client.post(f"/student/saved/{opp.opportunity_id}")
    assert resp_post.status_code == 302 and "/login" in resp_post.headers["Location"]
    assert fake_db["saved_opportunities"] == {}


# ---------- FR-17: Save & duplicate prevention ----------

def test_student_saves_opportunity_successfully(student_client, fake_db, opp_store):
    opp = _seed_opp(fake_db, opp_store, title="Backend Intern")

    resp = student_client.post(f"/student/saved/{opp.opportunity_id}", follow_redirects=True)
    assert resp.status_code == 200
    assert b"Opportunity saved." in resp.data
    assert b"Backend Intern" in resp.data
    assert b"Brightworks" in resp.data

    assert len(fake_db["saved_opportunities"]) == 1
    saved = next(iter(fake_db["saved_opportunities"].values()))
    assert saved.student_profile_id == fake_db["profiles"][1].student_profile_id
    assert saved.opportunity_id == opp.opportunity_id


def test_student_saves_via_form_and_safe_next_redirect(student_client, fake_db, opp_store):
    opp = _seed_opp(fake_db, opp_store, title="Data Intern")

    detail_url = f"/opportunities/{opp.opportunity_id}"
    resp = student_client.post(
        "/student/saved",
        data={"opportunity_id": opp.opportunity_id, "next": detail_url},
    )
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith(detail_url)

    detail_page = student_client.get(detail_url)
    assert detail_page.status_code == 200
    assert b"Remove from saved" in detail_page.data
    assert b"Save opportunity" not in detail_page.data

    # External next URL must be ignored (no open redirect)
    opp2 = _seed_opp(fake_db, opp_store, title="Frontend Intern")
    resp2 = student_client.post(
        f"/student/saved/{opp2.opportunity_id}",
        data={"next": "https://evil.example/steal"},
    )
    assert resp2.status_code == 302
    assert "evil.example" not in resp2.headers["Location"]
    assert resp2.headers["Location"].endswith("/student/saved")


def test_student_cannot_save_same_opportunity_twice(student_client, fake_db, opp_store):
    opp = _seed_opp(fake_db, opp_store)

    first = student_client.post(f"/student/saved/{opp.opportunity_id}")
    assert first.status_code == 302

    second = student_client.post(f"/student/saved/{opp.opportunity_id}")
    assert second.status_code == 400
    assert b"already saved" in second.data
    assert len(fake_db["saved_opportunities"]) == 1

    with pytest.raises(DuplicateSavedOpportunityError):
        SavedOpportunity.save(fake_db["profiles"][1].student_profile_id, opp.opportunity_id)


# ---------- FR-17: Invalid, deleted, closed, archived, draft, hidden ----------

def test_invalid_deleted_draft_archived_hidden_and_closed_opportunities_are_rejected(
        student_client, fake_db, opp_store):
    draft = _seed_opp(fake_db, opp_store, status="draft", title="Draft Role")
    archived = _seed_opp(fake_db, opp_store, status="archived", title="Archived Role")
    hidden = _seed_opp(fake_db, opp_store, status="hidden", title="Hidden Role")
    closed = _seed_opp(fake_db, opp_store, status="closed", title="Closed Role")
    expired = _seed_opp(fake_db, opp_store, status="published", deadline=PAST, title="Expired Role")

    assert student_client.post("/student/saved/9999").status_code == 404
    assert student_client.post("/student/saved", data={}).status_code == 400
    assert student_client.post(f"/student/saved/{draft.opportunity_id}").status_code == 404
    assert student_client.post(f"/student/saved/{archived.opportunity_id}").status_code == 404
    assert student_client.post(f"/student/saved/{hidden.opportunity_id}").status_code == 404

    resp_closed = student_client.post(f"/student/saved/{closed.opportunity_id}")
    assert resp_closed.status_code == 400
    assert b"closed" in resp_closed.data

    resp_expired = student_client.post(f"/student/saved/{expired.opportunity_id}")
    assert resp_expired.status_code == 400
    assert b"deadline" in resp_expired.data

    assert fake_db["saved_opportunities"] == {}


# ---------- FR-18: Manage Saved Opportunities, Empty State, Removal ----------

def test_saved_opportunities_empty_state_and_display(student_client, fake_db, opp_store):
    empty_resp = student_client.get("/student/saved")
    assert empty_resp.status_code == 200
    assert b"Nothing saved yet" in empty_resp.data
    assert b"Browse opportunities" in empty_resp.data

    opp = _seed_opp(fake_db, opp_store, title="Cloud Engineering Intern", org_name="NileTech")
    student_client.post(f"/student/saved/{opp.opportunity_id}")

    page = student_client.get("/student/saved")
    assert page.status_code == 200
    assert b"Cloud Engineering Intern" in page.data
    assert b"NileTech" in page.data
    assert f'/opportunities/{opp.opportunity_id}'.encode() in page.data
    assert f'/student/applications/apply/{opp.opportunity_id}'.encode() in page.data
    assert b"Remove" in page.data


def test_student_can_remove_saved_opportunity_and_resave(student_client, fake_db, opp_store):
    opp = _seed_opp(fake_db, opp_store, title="ML Intern")
    student_client.post(f"/student/saved/{opp.opportunity_id}")
    saved = next(iter(fake_db["saved_opportunities"].values()))

    remove_resp = student_client.post(
        f"/student/saved/{saved.saved_opportunity_id}/remove",
        follow_redirects=True,
    )
    assert remove_resp.status_code == 200
    assert b"Opportunity removed from saved list." in remove_resp.data
    assert b"Nothing saved yet" in remove_resp.data
    assert fake_db["saved_opportunities"] == {}

    # Removing non-existent saved item returns 404
    assert student_client.post(f"/student/saved/{saved.saved_opportunity_id}/remove").status_code == 404

    # Student can save the same opportunity again after removing it
    resave_resp = student_client.post(f"/student/saved/{opp.opportunity_id}", follow_redirects=True)
    assert resave_resp.status_code == 200
    assert b"ML Intern" in resave_resp.data
    assert len(fake_db["saved_opportunities"]) == 1


def test_unavailable_saved_opportunities_are_marked_unavailable_and_removable(
        student_client, fake_db, opp_store):
    closed_opp = _seed_opp(fake_db, opp_store, title="Was Open Now Closed")
    expired_opp = _seed_opp(fake_db, opp_store, title="Was Open Now Expired")
    archived_opp = _seed_opp(fake_db, opp_store, title="Was Open Now Archived")
    deleted_opp = _seed_opp(fake_db, opp_store, title="Was Open Now Deleted")

    for opp in (closed_opp, expired_opp, archived_opp, deleted_opp):
        student_client.post(f"/student/saved/{opp.opportunity_id}")

    # Simulate lifecycle changes after the student saved them
    closed_opp.status = "closed"
    expired_opp.deadline = PAST
    archived_opp.status = "archived"
    del opp_store["opportunities"][deleted_opp.opportunity_id]

    resp = student_client.get("/student/saved")
    assert resp.status_code == 200
    assert b"Was Open Now Closed" in resp.data
    assert b"Was Open Now Expired" in resp.data
    assert b"Was Open Now Archived" in resp.data
    assert b"Unavailable opportunity" in resp.data
    assert resp.data.count(b"Unavailable</span>") == 4
    # None of them may offer an Apply button
    assert b"/student/applications/apply/" not in resp.data
    # Archived and deleted listings must not expose detail links
    assert f'/opportunities/{archived_opp.opportunity_id}'.encode() not in resp.data
    assert f'/opportunities/{deleted_opp.opportunity_id}'.encode() not in resp.data
    # Closed listing may still link to its closed details view
    assert f'/opportunities/{closed_opp.opportunity_id}'.encode() in resp.data


# ---------- Cross-student isolation & ownership ----------

def test_student_cannot_view_or_remove_another_students_saved_opportunities(
        client, fake_db, opp_store):
    opp1 = _seed_opp(fake_db, opp_store, title="Student One Role")
    opp2 = _seed_opp(fake_db, opp_store, title="Student Two Role")

    # Student 1 saves opp1
    client.post("/register", data=register_data(full_name="Student One", email="s1@example.com"))
    sign_in(client, "s1@example.com")
    client.post(f"/student/saved/{opp1.opportunity_id}")
    s1_saved = next(iter(fake_db["saved_opportunities"].values()))

    # Student 2 logs in and saves opp2
    client.post("/logout")
    client.post("/register", data=register_data(full_name="Student Two", email="s2@example.com"))
    sign_in(client, "s2@example.com")
    client.post(f"/student/saved/{opp2.opportunity_id}")

    # Student 2 only sees opp2, never opp1
    s2_page = client.get("/student/saved")
    assert s2_page.status_code == 200
    assert b"Student Two Role" in s2_page.data
    assert b"Student One Role" not in s2_page.data

    # Student 2 cannot remove Student 1's saved item
    forbidden_remove = client.post(f"/student/saved/{s1_saved.saved_opportunity_id}/remove")
    assert forbidden_remove.status_code == 403
    assert SavedOpportunity.find_by_id(s1_saved.saved_opportunity_id) is not None


# ---------- Search & navigation integration + CSRF ----------

def test_search_and_navigation_show_saved_links_and_actions(student_client, fake_db, opp_store):
    opp = _seed_opp(fake_db, opp_store, title="Searchable Role")

    dash = student_client.get("/student/dashboard")
    assert dash.status_code == 200
    assert b'href="/student/saved"' in dash.data

    search_before = student_client.get("/opportunities")
    assert search_before.status_code == 200
    assert b"Save opportunity" in search_before.data

    student_client.post(f"/student/saved/{opp.opportunity_id}")
    search_after = student_client.get("/opportunities")
    assert search_after.status_code == 200
    assert b"Remove from saved" in search_after.data


def test_csrf_protects_saved_opportunity_posts(fake_db, opp_store):
    app = make_app(fake_db["upload_dir"])
    app.config["CSRF_ENABLED"] = True
    csrf_client = app.test_client()

    User.register("Sara Ali", "sara@example.com", "secret123", "student")
    fake_db["profiles"][1] = __import__("app.models.student_profile", fromlist=["StudentProfile"]).StudentProfile(1, 1)
    with csrf_client.session_transaction() as s:
        s["user_id"] = 1
        s["role"] = "student"
        s["full_name"] = "Sara Ali"

    opp = _seed_opp(fake_db, opp_store)
    assert csrf_client.post(f"/student/saved/{opp.opportunity_id}").status_code == 400
    assert csrf_client.post("/student/saved", data={"opportunity_id": opp.opportunity_id}).status_code == 400
    assert csrf_client.post("/student/saved/1/remove").status_code == 400
    assert fake_db["saved_opportunities"] == {}


def test_admin_cannot_save_or_manage_saved_opportunities(client, fake_db, opp_store):
    opp = _seed_opp(fake_db, opp_store)
    admin = User(99, "Admin User", "admin@icp.edu", "unused", "admin", "active")
    fake_db["users"]["admin@icp.edu"] = admin
    with client.session_transaction() as s:
        s["user_id"] = admin.user_id
        s["role"] = "admin"
        s["full_name"] = admin.full_name

    assert client.get("/student/saved").status_code == 403
    assert client.post(f"/student/saved/{opp.opportunity_id}").status_code == 403


def test_saved_opportunity_model_sql_and_integrity_error(monkeypatch):
    import pymysql
    from app.models import saved_opportunity as saved_mod

    class FakeCursor:
        def __init__(self, rows=None, raise_integrity=False, rowcount=1, lastrowid=7):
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
            return self.rows

        def fetchone(self):
            return self.rows[0] if self.rows else None

    class FakeConn:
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

    # IntegrityError triggers rollback and raises DuplicateSavedOpportunityError
    err_conn = FakeConn(FakeCursor(raise_integrity=True))
    monkeypatch.setattr(saved_mod, "get_db", lambda: err_conn)
    with pytest.raises(DuplicateSavedOpportunityError):
        SavedOpportunity.save(1, 2)
    assert err_conn.rolled_back and not err_conn.committed

    # Successful save commits and returns lastrowid
    ok_conn = FakeConn(FakeCursor(lastrowid=42))
    monkeypatch.setattr(saved_mod, "get_db", lambda: ok_conn)
    assert SavedOpportunity.save(1, 2) == 42
    assert ok_conn.committed

    # Remove scopes DELETE by both saved_opportunity_id and student_profile_id
    rm_conn = FakeConn(FakeCursor(rowcount=1))
    monkeypatch.setattr(saved_mod, "get_db", lambda: rm_conn)
    assert SavedOpportunity.remove(42, 1) is True
    sql, params = rm_conn.cursor_obj.executed[0]
    assert "student_profile_id = %s" in sql and params == (42, 1)
    assert rm_conn.committed

    # list_by_student maps DB rows into normalized dicts
    row = {
        "saved_opportunity_id": 42,
        "student_profile_id": 1,
        "opportunity_id": 9,
        "saved_at": datetime(2026, 12, 10, 12, 0),
        "opp_id": 9,
        "employer_profile_id": 3,
        "title": "Security Intern",
        "description": "AppSec",
        "type": "internship",
        "location": "Cairo",
        "remote_status": "remote",
        "eligibility": "CS",
        "required_skills": "Python",
        "application_instructions": "Apply",
        "deadline": FUTURE,
        "status": "published",
        "published_at": datetime(2026, 12, 1, 9, 0),
        "created_at": None,
        "updated_at": None,
        "organization_name": "CyberSafe",
    }
    list_conn = FakeConn(FakeCursor(rows=[row]))
    monkeypatch.setattr(saved_mod, "get_db", lambda: list_conn)
    items = SavedOpportunity.list_by_student(1)
    assert len(items) == 1
    assert items[0]["title"] == "Security Intern"
    assert items[0]["organization_name"] == "CyberSafe"
    assert items[0]["is_available"] is True
    assert items[0]["can_view_details"] is True
