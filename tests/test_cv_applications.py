import io
import os
from datetime import date, datetime, timedelta

import pytest
from werkzeug.datastructures import FileStorage

from app.models.application import Application
from app.models.application_status_history import ApplicationStatusHistory
from app.models.cv import CV, MAX_FILE_SIZE_BYTES
from app.models.employer_profile import EmployerProfile
from app.models.interview import Interview
from app.models.opportunity import Opportunity
from app.models.user import User
from conftest import (
    TEST_PASSWORD,
    make_app,
    register_data,
    seed_employer_profile,
    sign_in,
)

VALID_PDF = b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\n%%EOF\n"
FUTURE = date.today() + timedelta(days=30)
PAST = date.today() - timedelta(days=2)


def _pdf_file(content=VALID_PDF, filename="resume.pdf", mimetype="application/pdf"):
    return (io.BytesIO(content), filename, mimetype)


def _complete_profile(fake_db, user_id=1):
    profile = fake_db["profiles"][user_id]
    profile.university = "Zewail City"
    profile.program = "Computer Science"
    profile.graduation_year = 2027
    profile.skills = "Python, SQL"
    return profile


def _seed_withdrawable_application(fake_db):
    profile = fake_db["profiles"][1]
    employer_user_id = User.register(
        "Brightworks HR", "hr-withdraw@example.com", TEST_PASSWORD, "employer"
    )
    employer = seed_employer_profile(
        fake_db, employer_user_id, organization_name="Brightworks"
    )
    opportunity = Opportunity(
        opportunity_id=1,
        employer_profile_id=employer.employer_profile_id,
        title="Software Engineering Intern",
        type="internship",
        location="Cairo",
        deadline=FUTURE,
        status="published",
        published_at=datetime.now(),
    )
    fake_db["opportunities"][opportunity.opportunity_id] = opportunity
    application = Application(
        application_id=1,
        student_profile_id=profile.student_profile_id,
        opportunity_id=opportunity.opportunity_id,
        current_status="submitted",
        submitted_at=datetime.now(),
    )
    fake_db["applications"][application.application_id] = application
    ApplicationStatusHistory.add(
        application.application_id, "", "submitted", profile.user_id,
        "Application submitted",
    )
    return application, employer


@pytest.fixture
def opp_store(monkeypatch):
    employers = {}
    opportunities = {}

    def emp_find_by_user_id(user_id):
        return employers.get(user_id)

    def emp_find_by_id(employer_profile_id):
        return next((e for e in employers.values() if e.employer_profile_id == employer_profile_id), None)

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

    def opp_list_published():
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
    monkeypatch.setattr(Opportunity, "list_published", staticmethod(opp_list_published))
    return {"employers": employers, "opportunities": opportunities}


def _seed_employer_and_opp(client, fake_db, opp_store, email="hr@brightworks.com",
                           org_name="Brightworks", status="published", deadline=FUTURE,
                           title="Software Engineering Intern"):
    if email.lower() not in fake_db["users"]:
        User.register(f"{org_name} HR", email.lower(), TEST_PASSWORD, "employer")
    user = fake_db["users"][email.lower()]
    if user.user_id not in opp_store["employers"]:
        pid = len(opp_store["employers"]) + 1
        opp_store["employers"][user.user_id] = EmployerProfile(
            employer_profile_id=pid, user_id=user.user_id,
            organization_name=org_name, verification_status="approved",
        )
    emp = opp_store["employers"][user.user_id]
    oid = len(opp_store["opportunities"]) + 1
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
    return user, emp, opp


# ---------- Pure CV.validate unit tests ----------

def test_cv_validate_accepts_valid_pdf_up_to_5mb():
    fs = FileStorage(stream=io.BytesIO(VALID_PDF), filename="My Resume.pdf", content_type="application/pdf")
    ok, err, data, name = CV.validate(fs)
    assert ok and err is None and data == VALID_PDF and name == "My_Resume.pdf"

    exact_5mb = b"%PDF-1.4\n" + (b"a" * (MAX_FILE_SIZE_BYTES - 9))
    fs_exact = FileStorage(stream=io.BytesIO(exact_5mb), filename="exact.pdf", content_type="application/pdf")
    ok2, err2, _, _ = CV.validate(fs_exact)
    assert ok2 and err2 is None


def test_cv_validate_rejects_bad_inputs():
    assert not CV.validate(None)[0]
    assert not CV.validate(FileStorage(stream=io.BytesIO(b""), filename=""))[0]
    assert "PDF" in CV.validate(FileStorage(stream=io.BytesIO(VALID_PDF), filename="cv.docx", content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document"))[1]
    assert "empty" in CV.validate(FileStorage(stream=io.BytesIO(b""), filename="empty.pdf", content_type="application/pdf"))[1]
    assert "valid PDF" in CV.validate(FileStorage(stream=io.BytesIO(b"NOT A PDF"), filename="fake.pdf", content_type="application/pdf"))[1]
    oversized = b"%PDF-1.4\n" + (b"x" * MAX_FILE_SIZE_BYTES)
    assert "5 MB" in CV.validate(FileStorage(stream=io.BytesIO(oversized), filename="big.pdf", content_type="application/pdf"))[1]


# ---------- FR-05 & FR-06: Upload, Replace, Remove CV ----------

def test_upload_cv_stores_file_outside_static_and_displays_on_profile(student_client, fake_db):
    resp = student_client.post(
        "/student/cv",
        data={"cv_file": _pdf_file(filename="Sara_CV.pdf")},
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert b"Your CV was uploaded" in resp.data
    assert b"Sara_CV.pdf" in resp.data

    cv = CV.get_active(fake_db["profiles"][1].student_profile_id)
    assert cv is not None and cv.file_name == "Sara_CV.pdf"
    disk_path = cv.resolve_disk_path(fake_db["upload_dir"])
    assert disk_path and os.path.isfile(disk_path)
    assert "static" not in disk_path

    profile_page = student_client.get("/student/profile").data
    assert b"Sara_CV.pdf" in profile_page
    assert b"No active CV uploaded" not in profile_page


def test_invalid_cv_upload_keeps_existing_cv(student_client, fake_db):
    student_client.post("/student/cv", data={"cv_file": _pdf_file(filename="first.pdf")},
                        content_type="multipart/form-data")
    first_cv = CV.get_active(1)

    resp = student_client.post(
        "/student/cv/replace",
        data={"cv_file": (io.BytesIO(b"plain text"), "notes.txt", "text/plain")},
        content_type="multipart/form-data",
    )
    assert resp.status_code == 400
    assert b"Only PDF files" in resp.data
    assert CV.get_active(1).cv_id == first_cv.cv_id


def test_oversized_cv_upload_is_rejected_and_keeps_existing_cv(student_client, fake_db):
    student_client.post("/student/cv", data={"cv_file": _pdf_file(filename="first.pdf")},
                        content_type="multipart/form-data")
    oversized = b"%PDF-1.4\n" + (b"x" * MAX_FILE_SIZE_BYTES)
    resp = student_client.post(
        "/student/cv/replace",
        data={"cv_file": _pdf_file(content=oversized, filename="huge.pdf")},
        content_type="multipart/form-data",
    )
    assert resp.status_code == 400
    assert b"5 MB" in resp.data
    assert CV.get_active(1).file_name == "first.pdf"


def test_replace_and_remove_cv_preserves_submitted_applications(student_client, fake_db, opp_store):
    _complete_profile(fake_db, 1)
    _, _, opp = _seed_employer_and_opp(student_client, fake_db, opp_store)

    student_client.post("/student/cv", data={"cv_file": _pdf_file(filename="v1.pdf")},
                        content_type="multipart/form-data")
    v1_cv = CV.get_active(1)

    # Apply using v1.pdf
    resp = student_client.post(
        f"/student/applications/apply/{opp.opportunity_id}",
        data={"cover_message": "Excited to join!", "confirm_eligibility": "on"},
        follow_redirects=True,
    )
    assert resp.status_code == 200 and b"Your application was submitted" in resp.data

    # Replace CV with v2.pdf
    resp = student_client.post(
        "/student/cv/replace",
        data={"cv_file": _pdf_file(filename="v2.pdf")},
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert resp.status_code == 200 and b"Your CV was replaced" in resp.data
    assert CV.get_active(1).file_name == "v2.pdf"
    assert not CV.find_by_id(v1_cv.cv_id).is_active

    # Submitted application STILL references v1.pdf!
    app_obj = Application.find_by_student_and_opportunity(1, opp.opportunity_id)
    assert app_obj.cv_id == v1_cv.cv_id

    # Remove active CV -> no active CV, but submitted application STILL keeps v1.pdf!
    resp = student_client.post("/student/cv/remove", follow_redirects=True)
    assert b"Your active CV was removed" in resp.data
    assert CV.get_active(1) is None
    detail_page = student_client.get(f"/student/applications/{app_obj.application_id}").data
    assert b"v1.pdf" in detail_page


# ---------- NFR-02 & NFR-05: CV Download Access Control ----------

def test_cv_download_access_control(client, fake_db, opp_store):
    # Register Student 1 & upload CV
    client.post("/register", data=register_data(email="s1@example.com"))
    _complete_profile(fake_db, 1)
    sign_in(client, "s1@example.com")
    client.post("/student/cv", data={"cv_file": _pdf_file(filename="s1.pdf")},
                content_type="multipart/form-data")
    cv1 = CV.get_active(1)

    # Seed Employer 1 (owns opp1) & Employer 2 (owns opp2)
    _, _, opp1 = _seed_employer_and_opp(client, fake_db, opp_store, email="e1@co.com", org_name="Org1")
    _, _, _ = _seed_employer_and_opp(client, fake_db, opp_store, email="e2@co.com", org_name="Org2")

    # Student 1 applies to opp1 using cv1
    sign_in(client, "s1@example.com")
    client.post(f"/student/applications/apply/{opp1.opportunity_id}",
                data={"confirm_eligibility": "on"})

    # Owner student CAN download
    resp = client.get(f"/student/cv/{cv1.cv_id}/download")
    assert resp.status_code == 200 and resp.mimetype == "application/pdf"
    assert resp.headers.get("X-Content-Type-Options") == "nosniff"
    resp.close()

    # Other student CANNOT download
    client.post("/logout")
    client.post("/register", data=register_data(full_name="Other Student", email="s2@example.com"))
    sign_in(client, "s2@example.com")
    resp = client.get(f"/student/cv/{cv1.cv_id}/download")
    assert resp.status_code == 403
    resp.close()

    # Reviewing employer (owns opp1) CAN download
    client.post("/logout")
    sign_in(client, "e1@co.com")
    resp = client.get(f"/student/cv/{cv1.cv_id}/download")
    assert resp.status_code == 200 and resp.mimetype == "application/pdf"
    resp.close()

    # Unrelated employer (owns opp2) CANNOT download
    client.post("/logout")
    sign_in(client, "e2@co.com")
    resp = client.get(f"/student/cv/{cv1.cv_id}/download")
    assert resp.status_code == 403
    resp.close()

    # Guest is redirected to login
    client.post("/logout")
    resp = client.get(f"/student/cv/{cv1.cv_id}/download")
    assert resp.status_code == 302 and "/login" in resp.headers["Location"]


# ---------- FR-19: Apply to Opportunity ----------

def test_apply_rejects_draft_closed_and_expired_listings(student_client, fake_db, opp_store):
    _complete_profile(fake_db, 1)
    student_client.post("/student/cv", data={"cv_file": _pdf_file()}, content_type="multipart/form-data")

    _, _, draft = _seed_employer_and_opp(student_client, fake_db, opp_store, status="draft")
    _, _, closed = _seed_employer_and_opp(student_client, fake_db, opp_store, status="closed")
    _, _, expired = _seed_employer_and_opp(student_client, fake_db, opp_store, status="published", deadline=PAST)

    assert student_client.get(f"/student/applications/apply/{draft.opportunity_id}").status_code == 404
    assert student_client.post(f"/student/applications/apply/{draft.opportunity_id}",
                               data={"confirm_eligibility": "on"}).status_code == 404

    resp_closed = student_client.post(f"/student/applications/apply/{closed.opportunity_id}",
                                      data={"confirm_eligibility": "on"})
    assert resp_closed.status_code == 400 and b"closed" in resp_closed.data

    resp_expired = student_client.post(f"/student/applications/apply/{expired.opportunity_id}",
                                       data={"confirm_eligibility": "on"})
    assert resp_expired.status_code == 400 and b"deadline" in resp_expired.data
    assert fake_db["applications"] == {}


def test_apply_requires_cv_complete_profile_and_eligibility_confirmation(student_client, fake_db, opp_store):
    _, _, opp = _seed_employer_and_opp(student_client, fake_db, opp_store)

    # Missing CV and incomplete profile and unchecked eligibility
    resp = student_client.post(f"/student/applications/apply/{opp.opportunity_id}", data={})
    assert resp.status_code == 400 and b"active CV" in resp.data
    assert fake_db["applications"] == {}

    # Upload CV, still incomplete profile
    student_client.post("/student/cv", data={"cv_file": _pdf_file()}, content_type="multipart/form-data")
    resp = student_client.post(f"/student/applications/apply/{opp.opportunity_id}",
                               data={"confirm_eligibility": "on"})
    assert resp.status_code == 400 and b"Complete your student profile" in resp.data
    assert fake_db["applications"] == {}

    # Complete profile, forget eligibility confirmation
    _complete_profile(fake_db, 1)
    resp = student_client.post(f"/student/applications/apply/{opp.opportunity_id}", data={})
    assert resp.status_code == 400 and b"eligibility" in resp.data
    assert fake_db["applications"] == {}


def test_apply_creates_single_record_and_initial_history_prevents_duplicate(student_client, fake_db, opp_store):
    _complete_profile(fake_db, 1)
    student_client.post("/student/cv", data={"cv_file": _pdf_file()}, content_type="multipart/form-data")
    _, _, opp = _seed_employer_and_opp(student_client, fake_db, opp_store)

    # Submit via SD-6 POST /applications
    resp = student_client.post(
        "/applications",
        data={
            "opportunity_id": opp.opportunity_id,
            "cover_message": "Built several Flask apps.",
            "confirm_eligibility": "on",
        },
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert b"Your application was submitted" in resp.data
    assert b"Submitted" in resp.data
    assert b"Built several Flask apps." in resp.data

    assert len(fake_db["applications"]) == 1
    app_obj = fake_db["applications"][1]
    assert app_obj.current_status == "submitted"

    history = ApplicationStatusHistory.list_by_application(app_obj.application_id)
    assert len(history) == 1
    assert history[0].old_status == "" and history[0].new_status == "submitted"

    # NFR-04: Duplicate submission is rejected and stores nothing new
    dup = student_client.post(
        f"/student/applications/apply/{opp.opportunity_id}",
        data={"cover_message": "Retry", "confirm_eligibility": "on"},
    )
    assert dup.status_code == 400 and b"already applied" in dup.data
    assert len(fake_db["applications"]) == 1


# ---------- FR-20: Application History & Timeline & Dashboard ----------

def test_application_history_empty_state_and_detail_privacy(client, fake_db, opp_store):
    client.post("/register", data=register_data(email="s1@example.com"))
    _complete_profile(fake_db, 1)
    sign_in(client, "s1@example.com")

    empty_page = client.get("/student/applications").data
    assert b"No applications yet" in empty_page and b"Find an opportunity" in empty_page

    # Upload CV, apply, and add a status transition
    client.post("/student/cv", data={"cv_file": _pdf_file()}, content_type="multipart/form-data")
    emp_user, _, opp = _seed_employer_and_opp(client, fake_db, opp_store)
    client.post(f"/student/applications/apply/{opp.opportunity_id}",
                data={"cover_message": "Hello!", "confirm_eligibility": "on"})
    app_obj = fake_db["applications"][1]
    app_obj.current_status = "under_review"
    ApplicationStatusHistory.add(app_obj.application_id, "submitted", "under_review",
                                 emp_user.user_id, "Moving to review")

    # History page & Dashboard show updated status
    hist_page = client.get("/student/applications").data
    assert b"Software Engineering Intern" in hist_page
    assert b"Brightworks" in hist_page
    assert b"Under Review" in hist_page

    dash_page = client.get("/student/dashboard").data
    assert b"Software Engineering Intern" in dash_page
    assert b"Under Review" in dash_page

    # Detail page shows full timeline
    detail_page = client.get(f"/student/applications/{app_obj.application_id}").data
    assert b"Application submitted" in detail_page
    assert b"Moving to review" in detail_page
    assert b"Under Review" in detail_page

    # Browse open opportunities marks applied
    browse_page = client.get("/student/applications/opportunities").data
    assert b"Applied" in browse_page

    # Another student cannot view Student 1's application detail
    client.post("/logout")
    client.post("/register", data=register_data(full_name="Student Two", email="s2@example.com"))
    sign_in(client, "s2@example.com")
    assert client.get(f"/student/applications/{app_obj.application_id}").status_code == 404


def test_suspended_student_cannot_upload_cv_or_apply(student_client, fake_db, opp_store):
    _complete_profile(fake_db, 1)
    _, _, opp = _seed_employer_and_opp(student_client, fake_db, opp_store)
    fake_db["users"]["sara@example.com"].account_status = "suspended"

    resp = student_client.post("/student/cv", data={"cv_file": _pdf_file()},
                               content_type="multipart/form-data")
    assert resp.status_code == 302 and "/login" in resp.headers["Location"]

    resp = student_client.post(f"/student/applications/apply/{opp.opportunity_id}",
                               data={"confirm_eligibility": "on"})
    assert resp.status_code == 302 and "/login" in resp.headers["Location"]
    assert fake_db["applications"] == {}


def test_csrf_protects_cv_and_application_posts(fake_db, opp_store):
    app = make_app(fake_db["upload_dir"])
    app.config["CSRF_ENABLED"] = True
    csrf_client = app.test_client()
    csrf_client.post("/register", data=register_data())
    # Register/login blocked without CSRF token, so simulate signed-in session
    with csrf_client.session_transaction() as s:
        s["user_id"] = 1
        s["role"] = "student"
        s["full_name"] = "Sara Ali"
    fake_db["users"]["sara@example.com"] = __import__("app.models.user", fromlist=["User"]).User(
        1, "Sara Ali", "sara@example.com", "hash", "student", "active"
    )
    fake_db["profiles"][1] = __import__("app.models.student_profile", fromlist=["StudentProfile"]).StudentProfile(1, 1)

    assert csrf_client.post("/student/cv", data={"cv_file": _pdf_file()},
                            content_type="multipart/form-data").status_code == 400
    assert csrf_client.post("/applications", data={"opportunity_id": 1}).status_code == 400
    assert csrf_client.post(
        "/student/applications/1/withdraw"
    ).status_code == 400


def test_student_can_withdraw_owned_application_and_employer_is_notified(
        student_client, fake_db):
    application, employer = _seed_withdrawable_application(fake_db)

    detail = student_client.get(
        f"/student/applications/{application.application_id}"
    )
    assert b"Withdraw application" in detail.data

    response = student_client.post(
        f"/student/applications/{application.application_id}/withdraw",
        follow_redirects=True,
    )

    assert response.status_code == 200
    assert b"Your application was withdrawn." in response.data
    assert application.current_status == "withdrawn"
    history = ApplicationStatusHistory.list_by_application(application.application_id)
    assert [entry.new_status for entry in history] == ["submitted", "withdrawn"]
    notifications = [
        notification
        for notification in fake_db["notifications"].values()
        if notification.user_id == employer.user_id
    ]
    assert len(notifications) == 1
    assert notifications[0].notification_type == "application_withdrawn"


def test_student_cannot_withdraw_application_with_scheduled_interview(
        student_client, fake_db):
    application, _ = _seed_withdrawable_application(fake_db)
    fake_db["interviews"][1] = Interview(
        interview_id=1,
        application_id=application.application_id,
        scheduled_at=datetime.now() + timedelta(days=1),
        mode="online",
    )

    response = student_client.post(
        f"/student/applications/{application.application_id}/withdraw",
        follow_redirects=True,
    )

    assert response.status_code == 200
    assert b"cannot be withdrawn because an interview is scheduled" in response.data
    assert application.current_status == "submitted"
    assert len(ApplicationStatusHistory.list_by_application(application.application_id)) == 1
    assert fake_db["notifications"] == {}


def test_student_cannot_withdraw_another_students_application(client, fake_db):
    client.post("/register", data=register_data())
    owner_profile = fake_db["profiles"][1]
    application, _ = _seed_withdrawable_application(fake_db)

    client.post("/logout")
    client.post(
        "/register",
        data=register_data(full_name="Student Two", email="student-two@example.com"),
    )
    sign_in(client, "student-two@example.com")

    response = client.post(
        f"/student/applications/{application.application_id}/withdraw"
    )

    assert response.status_code == 404
    assert application.student_profile_id == owner_profile.student_profile_id
    assert application.current_status == "submitted"
    assert len(ApplicationStatusHistory.list_by_application(application.application_id)) == 1


@pytest.mark.parametrize("status", ["accepted", "rejected", "withdrawn"])
def test_student_cannot_withdraw_application_in_terminal_status(
        student_client, fake_db, status):
    application, _ = _seed_withdrawable_application(fake_db)
    application.current_status = status

    response = student_client.post(
        f"/student/applications/{application.application_id}/withdraw",
        follow_redirects=True,
    )

    assert response.status_code == 200
    assert b"can no longer be withdrawn" in response.data
    assert application.current_status == status
    assert len(ApplicationStatusHistory.list_by_application(application.application_id)) == 1
    assert fake_db["notifications"] == {}
