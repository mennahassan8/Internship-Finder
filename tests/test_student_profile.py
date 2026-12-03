"""Unit tests for FR-04 Manage Student Profile."""
import pytest

from app.models.student_profile import StudentProfile
from conftest import register_data

VALID = {"full_name": "Sara Ali", "university": "Zewail City", "program": "Computer Science",
         "graduation_year": "2027", "skills": "python, sql", "interests": "data",
         "experience_summary": "Built a web app."}


# ---------- access control ----------
def test_guest_cannot_open_profile(client):
    resp = client.get("/student/profile")
    assert resp.status_code == 302 and "/login" in resp.headers["Location"]


def test_employer_cannot_open_student_profile(client):
    client.post("/register", data=register_data(email="hr@co.com", role="employer",
                                                organization_name="Co"))
    client.post("/login", data={"email": "hr@co.com", "password": "secret123"})
    assert client.get("/student/profile").status_code == 403


# ---------- view and save ----------
def test_profile_page_shows_name(student_client):
    resp = student_client.get("/student/profile")
    assert resp.status_code == 200 and b"Sara Ali" in resp.data


def test_save_valid_profile(student_client, fake_db):
    resp = student_client.post("/student/profile", data=VALID, follow_redirects=True)
    assert b"Your profile was saved" in resp.data
    profile = fake_db["profiles"][1]
    assert profile.university == "Zewail City" and profile.graduation_year == 2027


def test_change_full_name_updates_user(student_client, fake_db):
    student_client.post("/student/profile", data={**VALID, "full_name": "Sara Mohamed"})
    assert fake_db["users"]["sara@example.com"].full_name == "Sara Mohamed"


@pytest.mark.parametrize("field,value,message", [
    ("university", "", b"University is required"),
    ("program", "", b"Program is required"),
    ("graduation_year", "", b"Graduation year is required"),
    ("graduation_year", "20x7", b"Enter a year between"),
    ("graduation_year", "1900", b"Enter a year between"),
])
def test_invalid_profile_saves_nothing(student_client, fake_db, field, value, message):
    resp = student_client.post("/student/profile", data={**VALID, field: value})
    assert resp.status_code == 400 and message in resp.data
    assert fake_db["profiles"][1].university is None


# ---------- dashboard ----------
def test_dashboard_shows_profile_strength(student_client):
    resp = student_client.get("/student/dashboard")
    assert b"14%" in resp.data and b"Add your university" in resp.data   # only name filled


def test_strength_complete_profile():
    p = StudentProfile(1, 1, "Uni", "CS", 2027, "python", "data", "summary")
    assert p.strength("Sara Ali") == (100, "Your profile is complete")
