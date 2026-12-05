import os
import sys

import pytest
from werkzeug.security import generate_password_hash

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from app import create_app
from app.models.student_profile import StudentProfile
from app.models.user import User


@pytest.fixture
def fake_db(monkeypatch):
    db = {"users": {}, "profiles": {}}

    def find_by_email(email):
        return db["users"].get(email.lower())

    def register(full_name, email, password, role):
        uid = len(db["users"]) + 1
        db["users"][email.lower()] = User(uid, full_name, email.lower(),
                                          generate_password_hash(password), role, "active")
        return uid

    def find_by_id(user_id):
        return next((u for u in db["users"].values() if u.user_id == user_id), None)

    def update_full_name(user_id, full_name):
        for u in db["users"].values():
            if u.user_id == user_id:
                u.full_name = full_name

    monkeypatch.setattr(User, "find_by_email", staticmethod(find_by_email))
    monkeypatch.setattr(User, "register", staticmethod(register))
    monkeypatch.setattr(User, "find_by_id", staticmethod(find_by_id))
    monkeypatch.setattr(User, "update_full_name", staticmethod(update_full_name))

    def create_empty(user_id):
        pid = len(db["profiles"]) + 1
        db["profiles"][user_id] = StudentProfile(pid, user_id)
        return pid

    def get_by_user(user_id):
        return db["profiles"].get(user_id)

    monkeypatch.setattr(StudentProfile, "create_empty", staticmethod(create_empty))
    monkeypatch.setattr(StudentProfile, "get_by_user", staticmethod(get_by_user))
    monkeypatch.setattr(StudentProfile, "save", lambda self: None)
    return db


def make_app():
    app = create_app()
    app.config.update(TESTING=True, SECRET_KEY="test", CSRF_ENABLED=False)
    return app


@pytest.fixture
def client(fake_db):
    return make_app().test_client()


def register_data(**overrides):
    data = {"full_name": "Sara Ali", "email": "sara@example.com", "role": "student",
            "password": "secret123"}
    data.update(overrides)
    return data


@pytest.fixture
def student_client(client):
    client.post("/register", data=register_data())
    client.post("/login", data={"email": "sara@example.com", "password": "secret123"})
    return client


def sign_in(client, email, password="secret123"):
    return client.post("/login", data={"email": email, "password": password})
