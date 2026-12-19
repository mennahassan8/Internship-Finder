from pathlib import Path

from app.services.auth_service import next_allowed_for_role
from conftest import TEST_PASSWORD, register_and_login
from test_cv_applications import _complete_profile, _pdf_file, _seed_employer_and_opp, opp_store

CSS = Path(__file__).resolve().parents[1] / "src" / "app" / "static" / "css" / "style.css"


def test_employer_is_notified_when_a_student_applies(student_client, fake_db, opp_store):
    _complete_profile(fake_db, 1)
    student_client.post("/student/cv", data={"cv_file": _pdf_file()},
                        content_type="multipart/form-data")
    employer, _, opp = _seed_employer_and_opp(student_client, fake_db, opp_store)
    student_client.post("/applications", data={"opportunity_id": opp.opportunity_id,
                                               "cover_message": "Hello",
                                               "confirm_eligibility": "on"})
    sent = [n for n in fake_db["notifications"].values()
            if n.user_id == employer.user_id and n.notification_type == "application_submitted"]
    assert len(sent) == 1
    assert "applied to Software Engineering Intern" in sent[0].message


def test_failed_application_sends_no_notification(student_client, fake_db, opp_store):
    _complete_profile(fake_db, 1)
    _, _, opp = _seed_employer_and_opp(student_client, fake_db, opp_store)
    student_client.post("/applications", data={"opportunity_id": opp.opportunity_id})
    assert not [n for n in fake_db["notifications"].values()
                if n.notification_type == "application_submitted"]


def test_next_page_must_match_the_role():
    assert next_allowed_for_role("/student/applications", "student")
    assert not next_allowed_for_role("/student/applications", "employer")
    assert not next_allowed_for_role("/admin/accounts", "student")
    assert next_allowed_for_role("/employer/listings?x=1", "employer")
    assert next_allowed_for_role("/opportunities/3", "employer")
    assert next_allowed_for_role("/notifications/", "admin")
    assert not next_allowed_for_role("//evil.example.com", "student")
    assert next_allowed_for_role("/studentish", "employer")


def test_login_ignores_next_page_of_another_role(client, fake_db):
    register_and_login(client, email="hr@brightworks.com", role="employer")
    client.post("/logout")
    resp = client.post("/login?next=/student/applications",
                       data={"email": "hr@brightworks.com", "password": TEST_PASSWORD})
    assert resp.status_code == 302
    assert "/student/" not in resp.headers["Location"]


def test_login_still_follows_next_page_of_own_role(client, fake_db):
    register_and_login(client)
    client.post("/logout")
    resp = client.post("/login?next=/student/applications",
                       data={"email": "sara@example.com", "password": TEST_PASSWORD})
    assert resp.headers["Location"].endswith("/student/applications")


def test_save_button_is_styled_and_next_to_apply(student_client, fake_db, opp_store):
    _, _, opp = _seed_employer_and_opp(student_client, fake_db, opp_store)
    html = student_client.get(f"/opportunities/{opp.opportunity_id}").data.decode()
    actions = html[html.index('class="action-row detail-actions"'):]
    assert 'class="btn btn-outline">Save opportunity</button>' in actions
    assert "Apply now" in actions
    assert '<button type="submit">' not in html


VIEWS = CSS.parents[2] / "views"


def _template_line(name, marker):
    for line in (VIEWS / name).read_text(encoding="utf-8").splitlines():
        if marker in line:
            return line
    raise AssertionError(marker)


def test_result_count_uses_singular_for_one(app):
    from jinja2 import Environment

    line = _template_line("opportunities/index.html", 'class="search-count"')
    render = Environment().from_string(line).render
    assert "1 opportunity</p>" in render(opportunities=[1])
    assert "3 opportunities</p>" in render(opportunities=[1, 2, 3])
    assert "0 opportunities</p>" in render(opportunities=[])


def test_pending_employer_sees_disabled_publish():
    from jinja2 import Environment

    line = _template_line("employer/listing_manager.html", ">Publish</button>")

    class Profile:
        def __init__(self, ok):
            self.ok = ok

        def is_approved(self):
            return self.ok

    render = Environment().from_string(line).render
    assert "disabled" in render(profile=Profile(False))
    assert "disabled" not in render(profile=Profile(True))


def test_css_fixes_present():
    css = CSS.read_text(encoding="utf-8")
    assert ".password-toggle svg[hidden] { display: none; }" in css
    assert "@media (max-width: 1180px)" in css
    assert ".btn:disabled" in css


def test_setup_docs_list_only_existing_seed_files():
    root = CSS.parents[4]
    for name in ("README.md", "deployment/SETUP.md", "docs/DEMO_SCRIPT.md"):
        text = (root / name).read_text(encoding="utf-8")
        assert "seed_employer.sql" not in text and "seed_cv_applications.sql" not in text
    assert not (root / "src" / "database" / "seed_employer.sql").exists()
