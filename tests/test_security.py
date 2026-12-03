"""Wednesday – session handling, permissions and CSRF (FR-02, FR-03, NFR-02)."""
import re

import pytest

from conftest import make_app, register_data, sign_in


# ---------- session re-checked on every request ----------
def test_suspended_while_signed_in_loses_session(student_client, fake_db):
    fake_db["users"]["sara@example.com"].account_status = "suspended"
    resp = student_client.get("/student/dashboard", follow_redirects=True)
    assert b"Your session has ended" in resp.data and b"Sign in to your account" in resp.data
    assert b"Please sign in to continue" not in resp.data          # only one message


def test_deleted_account_loses_session(student_client, fake_db):
    fake_db["users"].clear()
    resp = student_client.get("/student/profile")
    assert resp.status_code == 302 and "/login" in resp.headers["Location"]


def test_role_change_takes_effect_immediately(student_client, fake_db):
    fake_db["users"]["sara@example.com"].role = "employer"
    assert student_client.get("/student/dashboard").status_code == 403


def test_new_session_on_login(client):
    """Session fixation: anything in the old session is dropped at login."""
    client.post("/register", data=register_data())
    with client.session_transaction() as s:
        s["planted"] = "x"
    sign_in(client, "sara@example.com")
    with client.session_transaction() as s:
        assert "planted" not in s and s["user_id"] == 1


# ---------- login redirect ----------
@pytest.mark.parametrize("bad_next", ["//evil.com", "/\\evil.com", "https://evil.com", "evil.com"])
def test_login_never_redirects_outside(client, bad_next):
    client.post("/register", data=register_data())
    resp = client.post("/login", data={"email": "sara@example.com", "password": "secret123",
                                       "next": bad_next})
    assert "evil.com" not in resp.headers["Location"]


# ---------- CSRF ----------
@pytest.fixture
def csrf_client(fake_db):
    app = make_app()
    app.config["CSRF_ENABLED"] = True
    return app.test_client()


def token_from(page):
    return re.search(rb'name="csrf_token" value="([^"]+)"', page).group(1).decode()


def test_post_without_token_is_rejected(csrf_client, fake_db):
    resp = csrf_client.post("/register", data=register_data())
    assert resp.status_code == 400 and b"This form has expired" in resp.data
    assert fake_db["users"] == {}


def test_post_with_wrong_token_is_rejected(csrf_client):
    csrf_client.get("/register")
    resp = csrf_client.post("/register", data={**register_data(), "csrf_token": "forged"})
    assert resp.status_code == 400


def test_full_flow_with_tokens(csrf_client, fake_db):
    t = token_from(csrf_client.get("/register").data)
    assert csrf_client.post("/register", data={**register_data(), "csrf_token": t}).status_code == 302
    t = token_from(csrf_client.get("/login").data)
    resp = csrf_client.post("/login", data={"email": "sara@example.com", "password": "secret123",
                                            "csrf_token": t})
    assert "/home" in resp.headers["Location"]
    t = token_from(csrf_client.get("/student/profile").data)
    resp = csrf_client.post("/student/profile", data={
        "full_name": "Sara Ali", "university": "Zewail City", "program": "CS",
        "graduation_year": "2027", "csrf_token": t})
    assert resp.status_code == 302 and fake_db["profiles"][1].university == "Zewail City"
    t = token_from(csrf_client.get("/student/dashboard").data)
    assert csrf_client.post("/logout", data={"csrf_token": t}).status_code == 302


def test_forged_logout_does_not_sign_out(csrf_client):
    t = token_from(csrf_client.get("/register").data)
    csrf_client.post("/register", data={**register_data(), "csrf_token": t})
    t = token_from(csrf_client.get("/login").data)
    csrf_client.post("/login", data={"email": "sara@example.com", "password": "secret123",
                                     "csrf_token": t})
    assert csrf_client.post("/logout").status_code == 400          # no token: another site
    assert csrf_client.get("/student/dashboard").status_code == 200   # still signed in


def test_rejected_cross_site_post_sets_no_cookie(csrf_client, fake_db):
    """A browser sends no session cookie with another site's POST (SameSite=Lax).
    The 400 answer must not set a new cookie, or it would sign the user out."""
    from conftest import make_app
    app = make_app()
    app.config["CSRF_ENABLED"] = True
    cookieless = app.test_client(use_cookies=False)
    resp = cookieless.post("/logout")
    assert resp.status_code == 400 and "Set-Cookie" not in resp.headers


# ---------- cookies ----------
def test_session_cookie_flags(client):
    client.post("/register", data=register_data())
    resp = sign_in(client, "sara@example.com")
    cookie = resp.headers["Set-Cookie"]
    assert "HttpOnly" in cookie and "SameSite=Lax" in cookie
