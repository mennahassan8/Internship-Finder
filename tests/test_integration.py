import pytest
from flask import Blueprint

from app.models.cv import CV
from app.services.auth_service import role_required
from conftest import (
    TEST_PASSWORD,
    make_app,
    register_and_login,
    register_data,
    seed_employer_profile,
    seed_opportunity,
    set_student_profile_fields,
    sign_in,
)


def build_app_with_teammates(upload_folder=None):
    app = make_app(upload_folder)

    search_bp = Blueprint("search", __name__)

    @search_bp.route("/opportunities")
    def index():
        return "search page"

    employer_bp = Blueprint("employer", __name__)

    @employer_bp.route("/employer/opportunities")
    @role_required("employer")
    def listings():
        return "employer listings"

    admin_bp = Blueprint("admin", __name__)

    @admin_bp.route("/admin/employers")
    @role_required("admin")
    def pending_employers():
        return "admin page"

    for bp in (search_bp, employer_bp, admin_bp):
        if bp.name not in app.blueprints:
            app.register_blueprint(bp)
    return app


@pytest.fixture
def team_client(fake_db):
    client = build_app_with_teammates(fake_db["upload_dir"]).test_client()
    client.post("/register", data=register_data())
    client.post("/register", data=register_data(email="hr@co.com", role="employer",
                                                organization_name="Co"))
    return client


def test_search_links_appear(team_client):
    assert b'action="/opportunities"' in team_client.get("/").data
    sign_in(team_client, "sara@example.com")
    page = team_client.get("/student/dashboard").data
    assert b"Browse opportunities" in page and b">Explore<" in page and b"View all" in page


def test_cv_card_appears_on_profile(team_client):
    sign_in(team_client, "sara@example.com")
    page = team_client.get("/student/profile").data
    assert b"Upload CV" in page
    assert b"CV upload (PDF, max 5 MB) will be available here soon." not in page


def test_teammate_gets_profile_and_current_user(team_client):
    sign_in(team_client, "sara@example.com")
    resp = team_client.get("/student/cv")
    assert resp.status_code == 200 and b"Your CV" in resp.data


PAGES = {
    "/student/dashboard": "student",
    "/student/profile": "student",
    "/student/cv": "student",
    "/student/applications": "student",
    "/student/applications/opportunities": "student",
    "/employer/opportunities": "employer",
    "/admin/employers": "admin",
}


@pytest.mark.parametrize("path", PAGES)
def test_guest_is_sent_to_login(team_client, path):
    resp = team_client.get(path)
    assert resp.status_code == 302 and "/login" in resp.headers["Location"]


@pytest.mark.parametrize("email,role", [("sara@example.com", "student"),
                                        ("hr@co.com", "employer")])
@pytest.mark.parametrize("path,allowed_role", PAGES.items())
def test_each_role_only_reaches_its_pages(team_client, email, role, path, allowed_role):
    sign_in(team_client, email)
    expected = 200 if role == allowed_role else 403
    assert team_client.get(path).status_code == expected


def test_public_search_open_to_everyone(team_client):
    assert team_client.get("/opportunities").status_code == 200


# ---------- Shared Integration Tests Using app.test_client() ----------

def test_all_domain_blueprints_registered(app):
    expected = {
        "main", "auth", "notification",
        "student", "cv", "application", "saved_opportunity", "recommendation",
        "search", "report",
        "employer_profile", "opportunity", "applicant_review", "interview",
        "employer_approval", "account_admin", "moderation",
    }
    assert expected.issubset(set(app.blueprints.keys()))


def test_integration_search_detail_save_and_remove_flow(app, fake_db):
    emp_user_id = 10
    emp = seed_employer_profile(fake_db, emp_user_id, organization_name="Brightworks")
    opp = seed_opportunity(
        fake_db, emp.employer_profile_id, title="Python Backend Intern", required_skills="Python, Flask"
    )

    test_client = app.test_client()
    register_and_login(test_client, full_name="Maya Chen", email="maya@university.edu")

    search_resp = test_client.get("/opportunities?q=Python")
    assert search_resp.status_code == 200
    assert b"Python Backend Intern" in search_resp.data

    detail_resp = test_client.get(f"/opportunities/{opp.opportunity_id}")
    assert detail_resp.status_code == 200
    assert b"Save opportunity" in detail_resp.data

    save_resp = test_client.post(f"/student/saved/{opp.opportunity_id}", follow_redirects=True)
    assert save_resp.status_code == 200
    assert b"Opportunity saved." in save_resp.data
    assert b"Python Backend Intern" in save_resp.data

    saved_item = next(iter(fake_db["saved_opportunities"].values()))
    remove_resp = test_client.post(
        f"/student/saved/{saved_item.saved_opportunity_id}/remove", follow_redirects=True
    )
    assert remove_resp.status_code == 200
    assert b"Nothing saved yet" in remove_resp.data


def test_integration_profile_recommendations_save_and_apply_flow(app, fake_db):
    emp = seed_employer_profile(fake_db, 10, organization_name="NileTech")
    opp_match = seed_opportunity(
        fake_db, emp.employer_profile_id, title="Python Data Intern", required_skills="Python, SQL"
    )
    opp_interest = seed_opportunity(
        fake_db,
        emp.employer_profile_id,
        title="Backend Engineering Trainee",
        required_skills="Docker",
        description="Learn backend architecture with mentors.",
    )

    test_client = app.test_client()
    register_and_login(test_client, full_name="Nehal Student", email="nehal@university.edu")
    student_user = fake_db["users"]["nehal@university.edu"]
    profile = set_student_profile_fields(
        fake_db,
        student_user.user_id,
        university="Zewail City",
        program="Computer Science",
        graduation_year=2027,
        skills="Python, SQL",
        interests="Backend",
    )
    CV.store(profile.student_profile_id, "cv.pdf", b"%PDF-1.4\n%%EOF", fake_db["upload_dir"])

    rec_skills = test_client.get("/student/recommendations")
    assert rec_skills.status_code == 200
    assert b"Python Data Intern" in rec_skills.data
    assert b"100% match" in rec_skills.data
    assert b"Backend Engineering Trainee" not in rec_skills.data

    rec_profile = test_client.get("/student/recommendations?strategy=profile")
    assert rec_profile.status_code == 200
    assert b"Backend Engineering Trainee" in rec_profile.data

    apply_resp = test_client.post(
        f"/student/applications/apply/{opp_match.opportunity_id}",
        data={"confirm_eligibility": "on", "cover_message": "Excited to join."},
        follow_redirects=True,
    )
    assert apply_resp.status_code == 200
    assert b"Application submitted" in apply_resp.data

    # Applied opportunity should no longer be recommended
    rec_after = test_client.get("/student/recommendations")
    assert rec_after.status_code == 200
    assert b"Python Data Intern" not in rec_after.data


def test_integration_role_boundaries_for_recommendations_and_saved(
        app, student_client, employer_client, admin_client):
    guest = app.test_client()
    assert guest.get("/opportunities").status_code == 200
    assert guest.get("/student/recommendations").status_code == 302
    assert guest.get("/student/saved").status_code == 302

    assert student_client.get("/student/recommendations").status_code == 200
    assert student_client.get("/student/saved").status_code == 200

    assert employer_client.get("/student/recommendations").status_code == 403
    assert employer_client.get("/student/saved").status_code == 403

    assert admin_client.get("/student/recommendations").status_code == 403
    assert admin_client.get("/student/saved").status_code == 403
