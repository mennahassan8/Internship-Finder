import io
from datetime import date, datetime, timedelta

import pytest

from app.models.application import Application
from app.models.application_status_history import ApplicationStatusHistory
from app.models.cv import CV
from app.models.employer_profile import EmployerProfile
from app.models.opportunity import Opportunity
from app.models.student_profile import StudentProfile
from app.models.user import User
from conftest import register_data, sign_in, TEST_PASSWORD

VALID_PDF = b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\n%%EOF\n"
FUTURE = date.today() + timedelta(days=30)


@pytest.fixture
def review_store(monkeypatch):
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

    def opp_list_by_employer(employer_profile_id):
        return [
            o for o in opportunities.values()
            if o.employer_profile_id == employer_profile_id and o.status != "archived"
        ]

    monkeypatch.setattr(EmployerProfile, "find_by_user_id", staticmethod(emp_find_by_user_id))
    monkeypatch.setattr(EmployerProfile, "find_by_id", staticmethod(emp_find_by_id))
    monkeypatch.setattr(Opportunity, "find_by_id", staticmethod(opp_find_by_id))
    monkeypatch.setattr(Opportunity, "list_by_employer", staticmethod(opp_list_by_employer))
    return {"employers": employers, "opportunities": opportunities}


def _create_employer(fake_db, review_store, email="hr@brightworks.com",
                     org_name="Brightworks"):
    uid = User.register(f"{org_name} HR", email, TEST_PASSWORD, "employer")
    user = fake_db["users"][email.lower()]
    pid = len(review_store["employers"]) + 1
    emp = EmployerProfile(
        employer_profile_id=pid,
        user_id=uid,
        organization_name=org_name,
        industry="Technology",
        location="Cairo, Egypt",
        contact_email=email,
        verification_status="approved",
    )
    review_store["employers"][uid] = emp
    return user, emp


def _create_opportunity(review_store, employer_profile_id,
                        title="Software Engineering Intern", status="published"):
    oid = max(review_store["opportunities"], default=0) + 1
    opp = Opportunity(
        opportunity_id=oid,
        employer_profile_id=employer_profile_id,
        title=title,
        description="Build features with senior engineers.",
        type="internship",
        location="Cairo, Egypt",
        remote_status="hybrid",
        eligibility="3rd- or 4th-year CS students.",
        required_skills="Python, SQL",
        application_instructions="Submit CV via ICP.",
        deadline=FUTURE,
        status=status,
        published_at=datetime.now() if status == "published" else None,
    )
    review_store["opportunities"][oid] = opp
    return opp


def _create_student_with_application(
    fake_db,
    opp,
    full_name="Maya Chen",
    email="maya@university.edu",
    university="Zewail City",
    program="Computer Science",
    graduation_year=2027,
    skills="Python, SQL, Flask",
    interests="Backend engineering",
    experience_summary="Built a Flask web portal.",
    cv_name="Maya_CV.pdf",
    cover_message="Excited to contribute to the team.",
    status="submitted",
    submitted_at=None,
):
    uid = User.register(full_name, email, TEST_PASSWORD, "student")
    pid = StudentProfile.create_empty(uid)
    profile = fake_db["profiles"][uid]
    profile.student_profile_id = pid
    profile.university = university
    profile.program = program
    profile.graduation_year = graduation_year
    profile.skills = skills
    profile.interests = interests
    profile.experience_summary = experience_summary

    cv_obj = None
    if cv_name:
        cv_obj = CV.store(pid, cv_name, VALID_PDF, fake_db["upload_dir"])

    aid = Application.create(
        student_profile_id=pid,
        opportunity_id=opp.opportunity_id,
        cv_id=cv_obj.cv_id if cv_obj else None,
        cover_message=cover_message,
        user_id=uid,
    )
    app_obj = fake_db["applications"][aid]
    if submitted_at is not None:
        app_obj.submitted_at = submitted_at
    if status != "submitted":
        app_obj.current_status = status
        ApplicationStatusHistory.add(
            aid, "submitted", status, uid, f"Moved to {status}"
        )
    return fake_db["users"][email.lower()], profile, cv_obj, app_obj


# ---------- Access control & authentication ----------

def test_guest_student_and_admin_denied_applicant_review(client, fake_db, review_store):
    _, emp = _create_employer(fake_db, review_store)
    opp = _create_opportunity(review_store, emp.employer_profile_id)
    _, _, _, app_obj = _create_student_with_application(fake_db, opp)

    # Guest -> redirected to login
    r1 = client.get(f"/employer/listings/{opp.opportunity_id}/applicants")
    assert r1.status_code == 302 and "/login" in r1.headers["Location"]
    r2 = client.get(f"/employer/applications/{app_obj.application_id}")
    assert r2.status_code == 302 and "/login" in r2.headers["Location"]

    # Student -> 403 Forbidden
    sign_in(client, "maya@university.edu")
    assert client.get(f"/employer/listings/{opp.opportunity_id}/applicants").status_code == 403
    assert client.get(f"/employer/applications/{app_obj.application_id}").status_code == 403

    # Admin -> 403 Forbidden
    client.post("/logout")
    User.register("Admin User", "admin@icp.edu", TEST_PASSWORD, "admin")
    fake_db["users"]["admin@icp.edu"].role = "admin"
    sign_in(client, "admin@icp.edu")
    assert client.get(f"/employer/listings/{opp.opportunity_id}/applicants").status_code == 403
    assert client.get(f"/employer/applications/{app_obj.application_id}").status_code == 403


def test_suspended_employer_loses_access_to_applicants(client, fake_db, review_store):
    emp_user, emp = _create_employer(fake_db, review_store)
    opp = _create_opportunity(review_store, emp.employer_profile_id)
    sign_in(client, emp_user.email)

    emp_user.account_status = "suspended"
    resp = client.get(f"/employer/listings/{opp.opportunity_id}/applicants")
    assert resp.status_code == 302 and "/login" in resp.headers["Location"]


# ---------- FR-21: Applicant list, filter, sort, empty state ----------

def test_employer_views_applicants_for_own_opportunity_and_listing_manager_link(
        client, fake_db, review_store):
    emp_user, emp = _create_employer(fake_db, review_store)
    published_opp = _create_opportunity(review_store, emp.employer_profile_id, title="Backend Intern", status="published")
    draft_opp = _create_opportunity(review_store, emp.employer_profile_id, title="Secret Draft", status="draft")
    _, _, cv_obj, app_obj = _create_student_with_application(fake_db, published_opp)

    sign_in(client, emp_user.email)

    # Listing manager links to View applicants for non-draft listings
    manager_resp = client.get("/employer/listings")
    assert manager_resp.status_code == 200
    assert f'/employer/listings/{published_opp.opportunity_id}/applicants'.encode() in manager_resp.data
    assert f'/employer/listings/{draft_opp.opportunity_id}/applicants'.encode() not in manager_resp.data

    resp = client.get(f"/employer/listings/{published_opp.opportunity_id}/applicants")
    assert resp.status_code == 200
    assert b"Backend Intern" in resp.data
    assert b"Maya Chen" in resp.data
    assert b"Zewail City" in resp.data
    assert b"Submitted" in resp.data
    assert b"Maya_CV.pdf" in resp.data
    assert f'/employer/applications/{app_obj.application_id}'.encode() in resp.data
    assert f'/student/cv/{cv_obj.cv_id}/download'.encode() in resp.data


def test_employer_filters_applicants_by_status(client, fake_db, review_store):
    emp_user, emp = _create_employer(fake_db, review_store)
    opp = _create_opportunity(review_store, emp.employer_profile_id)

    _create_student_with_application(
        fake_db, opp, full_name="Submitted Student", email="s1@uni.edu", status="submitted"
    )
    _create_student_with_application(
        fake_db, opp, full_name="Shortlisted Student", email="s2@uni.edu", status="shortlisted"
    )

    sign_in(client, emp_user.email)

    resp_shortlisted = client.get(
        f"/employer/listings/{opp.opportunity_id}/applicants?status=shortlisted"
    )
    assert resp_shortlisted.status_code == 200
    assert b"Shortlisted Student" in resp_shortlisted.data
    assert b"Submitted Student" not in resp_shortlisted.data

    # Unknown status filter falls back safely to all applicants
    resp_invalid = client.get(
        f"/employer/listings/{opp.opportunity_id}/applicants?status=bogus"
    )
    assert resp_invalid.status_code == 200
    assert b"Shortlisted Student" in resp_invalid.data
    assert b"Submitted Student" in resp_invalid.data

    # Empty filter result shows clear filter empty state
    resp_empty = client.get(
        f"/employer/listings/{opp.opportunity_id}/applicants?status=accepted"
    )
    assert resp_empty.status_code == 200
    assert b"No applicants match this status" in resp_empty.data
    assert b"Clear filters" in resp_empty.data


def test_employer_sorts_applicants_by_date(client, fake_db, review_store):
    emp_user, emp = _create_employer(fake_db, review_store)
    opp = _create_opportunity(review_store, emp.employer_profile_id)

    _create_student_with_application(
        fake_db,
        opp,
        full_name="Earlier Applicant",
        email="early@uni.edu",
        submitted_at=datetime(2026, 11, 1, 9, 0),
    )
    _create_student_with_application(
        fake_db,
        opp,
        full_name="Later Applicant",
        email="late@uni.edu",
        submitted_at=datetime(2026, 12, 10, 9, 0),
    )

    sign_in(client, emp_user.email)

    newest = client.get(f"/employer/listings/{opp.opportunity_id}/applicants?sort=newest").data
    assert newest.index(b"Later Applicant") < newest.index(b"Earlier Applicant")

    oldest = client.get(f"/employer/listings/{opp.opportunity_id}/applicants?sort=oldest").data
    assert oldest.index(b"Earlier Applicant") < oldest.index(b"Later Applicant")


def test_empty_applicant_list_shows_empty_state(client, fake_db, review_store):
    emp_user, emp = _create_employer(fake_db, review_store)
    opp = _create_opportunity(review_store, emp.employer_profile_id)
    sign_in(client, emp_user.email)

    resp = client.get(f"/employer/listings/{opp.opportunity_id}/applicants")
    assert resp.status_code == 200
    assert b"No applicants yet" in resp.data


# ---------- FR-21: Applicant detail, CV download auth, cross-employer isolation ----------

def test_employer_views_applicant_details_and_cv_download_uses_existing_auth(
        client, fake_db, review_store):
    emp_user, emp = _create_employer(fake_db, review_store)
    opp = _create_opportunity(review_store, emp.employer_profile_id)
    _, _, cv_obj, app_obj = _create_student_with_application(
        fake_db,
        opp,
        full_name="Omar Khaled",
        email="omar@university.edu",
        university="Zewail City",
        program="Data Science",
        graduation_year=2026,
        skills="Python, Pandas, SQL",
        interests="Data engineering and analytics",
        experience_summary="Completed a SQL warehouse project.",
        cover_message="I built an ETL pipeline in Python.",
        status="under_review",
    )

    sign_in(client, emp_user.email)
    resp = client.get(f"/employer/applications/{app_obj.application_id}")
    assert resp.status_code == 200
    assert b"Omar Khaled" in resp.data
    assert b"Zewail City" in resp.data
    assert b"Data Science" in resp.data
    assert b"2026" in resp.data
    assert b"Pandas" in resp.data
    assert b"Data engineering and analytics" in resp.data
    assert b"Completed a SQL warehouse project." in resp.data
    assert b"I built an ETL pipeline in Python." in resp.data
    assert b"Under Review" in resp.data
    assert b"Application submitted" in resp.data
    # Private account fields & disk paths must not leak
    assert TEST_PASSWORD.encode() not in resp.data
    assert b"omar@university.edu" not in resp.data
    assert b"uploads" not in resp.data
    # FR-22 integration hook displays current/allowed stages cleanly
    assert b"Shortlisted" in resp.data

    # CV link uses the existing authorized download route
    cv_url = f"/student/cv/{cv_obj.cv_id}/download"
    assert cv_url.encode() in resp.data
    cv_resp = client.get(cv_url)
    assert cv_resp.status_code == 200
    assert cv_resp.mimetype == "application/pdf"
    cv_resp.close()


def test_employer_cannot_access_another_employers_applicants_or_details(
        client, fake_db, review_store):
    _, emp1 = _create_employer(fake_db, review_store, email="hr1@org1.com", org_name="Org1")
    emp2_user, _ = _create_employer(fake_db, review_store, email="hr2@org2.com", org_name="Org2")

    opp1 = _create_opportunity(review_store, emp1.employer_profile_id, title="Org1 Role")
    _, _, cv1, app1 = _create_student_with_application(fake_db, opp1)

    sign_in(client, emp2_user.email)

    assert client.get(f"/employer/listings/{opp1.opportunity_id}/applicants").status_code == 404
    assert client.get(f"/employer/applications/{app1.application_id}").status_code == 404
    assert client.get("/employer/listings/9999/applicants").status_code == 404
    assert client.get("/employer/applications/9999").status_code == 404

    # Existing CV authorization also blocks unrelated employer
    cv_resp = client.get(f"/student/cv/{cv1.cv_id}/download")
    assert cv_resp.status_code == 403
    cv_resp.close()


def test_employer_without_profile_redirected_to_profile_setup(client, fake_db, review_store):
    uid = User.register("New HR", "newhr@co.com", TEST_PASSWORD, "employer")
    sign_in(client, "newhr@co.com")

    resp = client.get("/employer/listings/1/applicants")
    assert resp.status_code == 302 and "/employer/profile" in resp.headers["Location"]


# ---------- Repository query unit test (stubbed cursor) ----------

def test_application_employer_sql_queries_use_params_and_ownership(monkeypatch):
    from app.repositories.application_repository import ApplicationRepository
    from app.repositories.base_repository import BaseRepository

    class FakeCursor:
        def __init__(self, rows=None):
            self.rows = rows or []
            self.executed = []

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def execute(self, sql, params=None):
            self.executed.append((sql, params))

        def fetchall(self):
            return self.rows

        def fetchone(self):
            return self.rows[0] if self.rows else None

    class FakeConn:
        def __init__(self, cursor_obj):
            self.cursor_obj = cursor_obj

        def cursor(self):
            return self.cursor_obj

    row = {
        "application_id": 5,
        "student_profile_id": 2,
        "opportunity_id": 10,
        "cv_id": 8,
        "cover_message": "Hello",
        "current_status": "shortlisted",
        "submitted_at": datetime(2026, 12, 5, 10, 30),
        "student_name": "Maya Chen",
        "university": "Zewail City",
        "program": "CS",
        "graduation_year": 2027,
        "cv_file_name": "maya.pdf",
        "cv_file_size_bytes": 1024,
    }
    list_conn = FakeConn(FakeCursor(rows=[row]))
    monkeypatch.setattr(
        BaseRepository, "_default_connection", staticmethod(lambda: list_conn)
    )

    items = ApplicationRepository().list_by_opportunity(
        10, status="shortlisted", sort="oldest"
    )
    assert len(items) == 1
    assert items[0]["student_name"] == "Maya Chen"
    assert items[0]["has_cv"] is True
    sql, params = list_conn.cursor_obj.executed[0]
    assert "a.opportunity_id = %s" in sql
    assert "a.current_status = %s" in sql
    assert "a.submitted_at ASC" in sql
    assert params == [10, "shortlisted"]
    assert "password_hash" not in sql and "email" not in sql

    detail_conn = FakeConn(FakeCursor(rows=[]))
    monkeypatch.setattr(
        BaseRepository, "_default_connection", staticmethod(lambda: detail_conn)
    )
    assert ApplicationRepository().find_detail_for_employer(5, 99) is None
    d_sql, d_params = detail_conn.cursor_obj.executed[0]
    assert "o.employer_profile_id = %s" in d_sql
    assert d_params == (5, 99)
