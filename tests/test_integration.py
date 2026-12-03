"""Wednesday – integration with teammates' modules.

Small stand-in blueprints play the role of Nehal's search, Menna's CV and
applications, and Fedaa's employer pages, using the same endpoint names and
decorators agreed in docs/AUTH_INTEGRATION.md.
"""
import pytest
from flask import Blueprint, session
from jinja2 import ChoiceLoader, DictLoader

from app.models.student_profile import StudentProfile
from app.services.auth_service import current_user, role_required
from conftest import make_app, register_data, sign_in


def build_app_with_teammates():
    app = make_app()

    search_bp = Blueprint("search", __name__)

    @search_bp.route("/opportunities")
    def search():                                   # public page
        return "search page"

    cv_bp = Blueprint("cv", __name__)

    @cv_bp.route("/student/cv", methods=["GET", "POST"])
    @role_required("student")
    def upload_cv():
        profile = StudentProfile.get_or_create(session["user_id"])
        return f"cv for profile {profile.student_profile_id} of {current_user().email}"

    application_bp = Blueprint("application", __name__)

    @application_bp.route("/student/applications")
    @role_required("student")
    def history():
        return "applications"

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

    for bp in (search_bp, cv_bp, application_bp, employer_bp, admin_bp):
        app.register_blueprint(bp)
    app.jinja_loader = ChoiceLoader([
        app.jinja_loader,
        DictLoader({"cv/_cv_card.html": "<p>MENNA CV CARD</p>"}),
    ])
    return app


@pytest.fixture
def team_client(fake_db):
    client = build_app_with_teammates().test_client()
    client.post("/register", data=register_data())
    client.post("/register", data=register_data(email="hr@co.com", role="employer",
                                                organization_name="Co"))
    return client


# ---------- links appear automatically ----------
def test_search_links_appear(team_client):
    assert b'action="/opportunities"' in team_client.get("/").data      # landing search box
    sign_in(team_client, "sara@example.com")
    page = team_client.get("/student/dashboard").data
    assert b"Browse opportunities" in page and b">Explore<" in page and b"View all" in page


def test_cv_card_appears_on_profile(team_client):
    sign_in(team_client, "sara@example.com")
    page = team_client.get("/student/profile").data
    assert b"MENNA CV CARD" in page and b"No CV uploaded" not in page


def test_teammate_gets_profile_and_current_user(team_client):
    sign_in(team_client, "sara@example.com")
    assert team_client.get("/student/cv").data == b"cv for profile 1 of sara@example.com"


# ---------- NFR-02: every role against every protected page ----------
PAGES = {
    "/student/dashboard": "student", "/student/profile": "student", "/student/cv": "student",
    "/student/applications": "student", "/employer/opportunities": "employer",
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
