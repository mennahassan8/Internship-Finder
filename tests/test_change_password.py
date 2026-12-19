import pytest
from werkzeug.security import check_password_hash, generate_password_hash

from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.services.account_service import (PasswordChangeError, change_password,
                                          check_password_change)
from conftest import TEST_PASSWORD, register_and_login, sign_in

NEW_PASSWORD = "BrandNew456$"


@pytest.fixture
def password_store(fake_db, monkeypatch):
    def update_password(self, user_id, new_password, *, commit=True):
        for user in fake_db["users"].values():
            if user.user_id == user_id:
                user.password_hash = generate_password_hash(new_password)
                return 1
        return 0

    monkeypatch.setattr(UserRepository, "update_password", update_password)
    return fake_db


def make_user():
    return User(1, "Sara Ali", "sara@example.com", generate_password_hash(TEST_PASSWORD),
                "student", "active", None)


def form(current=TEST_PASSWORD, new=NEW_PASSWORD, confirm=None):
    return {"current_password": current, "new_password": new,
            "confirm_password": new if confirm is None else confirm}


@pytest.mark.parametrize("data,field,message", [
    (form(current=""), "current_password", "Enter your current password"),
    (form(current="WrongPass123!"), "current_password", "incorrect"),
    (form(current="x" * 200), "current_password", "incorrect"),
    (form(new="short1!A"[:5]), "new_password", ""),
    (form(new="alllowercase1!"), "new_password", ""),
    (form(new=TEST_PASSWORD), "new_password", "different from your current"),
    (form(confirm=""), "confirm_password", "Type the new password again"),
    (form(confirm="Different456$"), "confirm_password", "do not match"),
])
def test_rules(data, field, message):
    errors = check_password_change(make_user(), data["current_password"],
                                   data["new_password"], data["confirm_password"])
    assert field in errors and message in errors[field]


def test_valid_change_has_no_errors_and_saves_hash():
    saved = {}

    class Repo:
        def update_password(self, user_id, new_password):
            saved[user_id] = new_password

    change_password(make_user(), TEST_PASSWORD, NEW_PASSWORD, NEW_PASSWORD, repository=Repo())
    assert saved == {1: NEW_PASSWORD}


def test_invalid_change_raises_with_all_errors():
    with pytest.raises(PasswordChangeError) as exc:
        change_password(make_user(), "bad", "weak", "other")
    assert set(exc.value.errors) == {"current_password", "new_password", "confirm_password"}


def test_page_requires_sign_in(client):
    resp = client.get("/account/password")
    assert resp.status_code == 302 and "/login" in resp.headers["Location"]


@pytest.mark.parametrize("role,email", [("student", "sara@example.com"),
                                        ("employer", "hr@brightworks.com")])
def test_page_opens_for_every_role(client, fake_db, role, email):
    register_and_login(client, email=email, role=role)
    resp = client.get("/account/password")
    assert resp.status_code == 200
    assert b"Current password" in resp.data and b"Confirm new password" in resp.data


def test_admin_can_open_the_page(admin_client):
    assert admin_client.get("/account/password").status_code == 200


def test_successful_change_updates_login(client, password_store):
    register_and_login(client)
    resp = client.post("/account/password", data=form(), follow_redirects=True)
    assert b"Your password was changed" in resp.data
    user = password_store["users"]["sara@example.com"]
    assert check_password_hash(user.password_hash, NEW_PASSWORD)
    with client.session_transaction() as sess:
        assert sess["user_id"] == user.user_id
    client.post("/logout")
    assert sign_in(client, "sara@example.com", TEST_PASSWORD).status_code == 401
    assert sign_in(client, "sara@example.com", NEW_PASSWORD).status_code == 302


def test_wrong_current_password_changes_nothing(client, password_store):
    register_and_login(client)
    before = password_store["users"]["sara@example.com"].password_hash
    resp = client.post("/account/password", data=form(current="WrongPass123!"))
    assert resp.status_code == 400
    assert b"current password is incorrect" in resp.data
    assert password_store["users"]["sara@example.com"].password_hash == before


def test_password_values_are_not_echoed_back(client, password_store):
    register_and_login(client)
    resp = client.post("/account/password", data=form(confirm="Mismatch456$"))
    assert resp.status_code == 400
    assert NEW_PASSWORD.encode() not in resp.data
    assert TEST_PASSWORD.encode() not in resp.data


def test_nav_shows_password_link(client, fake_db):
    register_and_login(client)
    assert b'href="/account/password"' in client.get("/student/dashboard").data
