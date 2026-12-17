import pytest
from flask import Blueprint

from app.services.auth_service import role_required
from conftest import TEST_PASSWORD, make_app, register_data, sign_in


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
