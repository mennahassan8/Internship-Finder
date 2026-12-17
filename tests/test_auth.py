import pytest
from werkzeug.security import generate_password_hash

from app.models.user import User
from conftest import TEST_PASSWORD, register_data


def test_register_success_redirects_to_login(client, fake_db):
    resp = client.post("/register", data=register_data())
    assert resp.status_code == 302 and "/login" in resp.headers["Location"]
    assert "sara@example.com" in fake_db["users"]


def test_register_student_creates_profile(client, fake_db):
    client.post("/register", data=register_data())
    assert 1 in fake_db["profiles"]


def test_register_password_is_hashed(client, fake_db):
    client.post("/register", data=register_data())
    assert fake_db["users"]["sara@example.com"].password_hash != TEST_PASSWORD


@pytest.mark.parametrize("field,value,message", [
    ("full_name", "", b"Full name is required"),
    ("email", "not-an-email", b"valid email"),
    ("password", "short", b"between 8 and 64"),
])
def test_register_invalid_fields_create_nothing(client, fake_db, field, value, message):
    resp = client.post("/register", data=register_data(**{field: value}))
    assert resp.status_code == 400 and message in resp.data
    assert fake_db["users"] == {}


def test_register_duplicate_email(client):
    client.post("/register", data=register_data())
    resp = client.post("/register", data=register_data(full_name="Other"))
    assert resp.status_code == 400 and b"already exists" in resp.data


def test_register_employer_needs_organization(client):
    resp = client.post("/register", data=register_data(role="employer"))
    assert resp.status_code == 400 and b"Organization name is required" in resp.data


def test_login_student_opens_dashboard(client):
    client.post("/register", data=register_data())
    resp = client.post("/login", data={"email": "sara@example.com", "password": TEST_PASSWORD},
                       follow_redirects=True)
    assert b"Student dashboard" in resp.data and b"Sara" in resp.data


@pytest.mark.parametrize("email,password", [
    ("sara@example.com", "wrongpass"),
    ("nobody@example.com", TEST_PASSWORD),
])
def test_login_wrong_credentials_generic_message(client, email, password):
    client.post("/register", data=register_data())
    resp = client.post("/login", data={"email": email, "password": password})
    assert resp.status_code == 401 and b"Invalid email or password" in resp.data


def test_login_suspended_account_refused(client, fake_db):
    client.post("/register", data=register_data())
    fake_db["users"]["sara@example.com"].account_status = "suspended"
    resp = client.post("/login", data={"email": "sara@example.com", "password": TEST_PASSWORD})
    assert resp.status_code == 403 and b"suspended" in resp.data


def test_login_returns_to_requested_page(client):
    client.post("/register", data=register_data())
    resp = client.post("/login", data={"email": "sara@example.com", "password": TEST_PASSWORD,
                                       "next": "/student/profile"})
    assert resp.headers["Location"].endswith("/student/profile")


def test_login_ignores_external_next(client):
    client.post("/register", data=register_data())
    resp = client.post("/login", data={"email": "sara@example.com", "password": TEST_PASSWORD,
                                       "next": "//evil.com"})
    assert "evil.com" not in resp.headers["Location"]


def test_logout_returns_to_landing(student_client):
    resp = student_client.post("/logout", follow_redirects=True)
    assert b"You have been signed out" in resp.data and b"Find work" in resp.data


def test_after_logout_protected_page_redirects_to_login(student_client):
    student_client.post("/logout")
    resp = student_client.get("/student/dashboard")
    assert resp.status_code == 302 and "/login" in resp.headers["Location"]


def test_signed_in_pages_are_not_cached(student_client):
    resp = student_client.get("/student/dashboard")
    assert "no-store" in resp.headers["Cache-Control"]


def test_register_employer_creates_pending_profile(client, fake_db):
    resp = client.post("/register", data=register_data(email="hr@co.com", role="employer",
                                                       organization_name="Brightworks"))
    assert resp.status_code == 302
    user_id = fake_db["users"]["hr@co.com"].user_id
    assert fake_db["employers"][user_id] == "Brightworks"
    assert user_id not in fake_db["profiles"]


# ---------- Round 2: registration rules, shared by both roles ----------

@pytest.mark.parametrize("field,value,message", [
    ("full_name", "Sara2", b"Full name can contain letters only (no numbers)."),
    ("email", "123@example.com",
     b"Email must include letters before the @ (numbers alone are not allowed)."),
    ("password", "StrongPass1", b"Password needs a special character."),
])
@pytest.mark.parametrize("role,extra", [
    ("student", {}),
    ("employer", {"organization_name": "Brightworks"}),
])
def test_register_round2_rules_apply_to_both_roles(
        client, fake_db, role, extra, field, value, message):
    resp = client.post("/register", data=register_data(
        role=role, **{field: value}, **extra
    ))
    assert resp.status_code == 400
    assert message in resp.data
    assert fake_db["users"] == {}


def test_register_never_echoes_rejected_password(client, fake_db):
    resp = client.post("/register", data=register_data(password="Zx9!bad"))
    assert resp.status_code == 400
    assert b"between 8 and 64" in resp.data
    assert b"Zx9!bad" not in resp.data
    assert fake_db["users"] == {}


def test_register_email_is_normalized_before_registration(client, fake_db):
    resp = client.post("/register", data=register_data(
        email="  Sara2@Example.COM  ", password="StrongPass123!"
    ))
    assert resp.status_code == 302
    assert "sara2@example.com" in fake_db["users"]
    assert fake_db["users"]["sara2@example.com"].email == "sara2@example.com"


def test_password_field_has_accessible_show_hide_toggle(client):
    for path in ("/register", "/login"):
        resp = client.get(path)
        assert resp.status_code == 200
        assert b'data-password-toggle' in resp.data
        assert b'type="button"' in resp.data
        assert b'aria-label="Show password"' in resp.data
        assert b'aria-pressed="false"' in resp.data
        assert b'aria-controls="password"' in resp.data
        assert b'js/password_toggle.js' in resp.data


def test_register_shows_strength_guidance_only_as_hint(client):
    resp = client.get("/register")
    assert b'data-strength-list' in resp.data
    assert b'data-check="special"' in resp.data
    assert b"Password requirements" in resp.data


def test_existing_demo_password_still_logs_in(client, fake_db):
    # Demo/seed accounts were created before the stronger registration rule.
    # Login must keep authenticating the existing hash unchanged.
    fake_db["users"]["hr@brightworks.com"] = User(
        1, "HR Team", "hr@brightworks.com",
        generate_password_hash("Password123"), "employer", "active",
    )
    resp = client.post("/login", data={
        "email": "hr@brightworks.com", "password": "Password123",
    })
    assert resp.status_code == 302
    assert "/login" not in resp.headers["Location"]
