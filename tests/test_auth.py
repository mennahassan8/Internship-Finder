"""Unit tests for FR-01 Register and FR-02 Log In.

The database is replaced by a small in-memory fake, so these tests
run without MySQL.
"""
import pytest
from werkzeug.security import generate_password_hash

from app import create_app
from app.models.user import User


@pytest.fixture
def fake_users(monkeypatch):
    users = {}

    def find_by_email(email):
        return users.get(email.lower())

    def register(full_name, email, password, role):
        uid = len(users) + 1
        users[email.lower()] = User(uid, full_name, email.lower(),
                                    generate_password_hash(password), role, "active")
        return uid

    monkeypatch.setattr(User, "find_by_email", staticmethod(find_by_email))
    monkeypatch.setattr(User, "register", staticmethod(register))
    return users


@pytest.fixture
def client(fake_users):
    app = create_app()
    app.config.update(TESTING=True, SECRET_KEY="test")
    return app.test_client()


def register_data(**overrides):
    data = {"full_name": "Sara Ali", "email": "sara@example.com", "role": "student",
            "password": "secret123"}
    data.update(overrides)
    return data


# ---------- FR-01 ----------
def test_register_success_redirects_to_login(client, fake_users):
    resp = client.post("/register", data=register_data())
    assert resp.status_code == 302 and "/login" in resp.headers["Location"]
    assert "sara@example.com" in fake_users


def test_register_password_is_hashed(client, fake_users):
    client.post("/register", data=register_data())
    assert fake_users["sara@example.com"].password_hash != "secret123"


@pytest.mark.parametrize("field,value,message", [
    ("full_name", "", b"Full name is required"),
    ("email", "not-an-email", b"valid email"),
    ("password", "short", b"at least 8"),
])
def test_register_invalid_fields_create_nothing(client, fake_users, field, value, message):
    resp = client.post("/register", data=register_data(**{field: value}))
    assert resp.status_code == 400 and message in resp.data
    assert fake_users == {}


def test_register_duplicate_email(client, fake_users):
    client.post("/register", data=register_data())
    resp = client.post("/register", data=register_data(full_name="Other"))
    assert resp.status_code == 400 and b"already exists" in resp.data


def test_register_employer_needs_organization(client):
    resp = client.post("/register", data=register_data(role="employer"))
    assert resp.status_code == 400 and b"Organization name is required" in resp.data


# ---------- FR-02 ----------
def test_login_success_starts_session(client):
    client.post("/register", data=register_data())
    resp = client.post("/login", data={"email": "sara@example.com", "password": "secret123"})
    assert resp.status_code == 302 and "/home" in resp.headers["Location"]
    with client.session_transaction() as s:
        assert s["role"] == "student"


@pytest.mark.parametrize("email,password", [
    ("sara@example.com", "wrongpass"),
    ("nobody@example.com", "secret123"),
])
def test_login_wrong_credentials_generic_message(client, email, password):
    client.post("/register", data=register_data())
    resp = client.post("/login", data={"email": email, "password": password})
    assert resp.status_code == 401 and b"Invalid email or password" in resp.data


def test_login_suspended_account_refused(client, fake_users):
    client.post("/register", data=register_data())
    fake_users["sara@example.com"].account_status = "suspended"
    resp = client.post("/login", data={"email": "sara@example.com", "password": "secret123"})
    assert resp.status_code == 403 and b"suspended" in resp.data
