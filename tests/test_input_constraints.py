import pytest

from app.utils.validators import validate_student_profile
from conftest import TEST_PASSWORD, register_data, sign_in
from test_admin import admin_client, admin_db

VALID = {"full_name": "Sara Ali", "university": "Zewail City", "program": "Computer Science",
         "graduation_year": "2027", "skills": "python, sql", "interests": "Data science",
         "experience_summary": "Built a web app with my team."}


@pytest.mark.parametrize("field,value,message", [
    ("full_name", "Sara 2", b"letters only"),
    ("university", "12345", b"more letters than numbers"),
    ("university", "<b>Zewail</b>", b"may contain letters"),
    ("program", "C", b"at least 2 characters"),
    ("program", "x" * 101, b"at most 100 characters"),
    ("graduation_year", "2099", b"Enter a year between"),
    ("graduation_year", "27", b"Enter a year between"),
    ("skills", "python, <script>", b"plain text"),
    ("skills", ", ".join(f"Skill{i}a" for i in range(21)), b"no more than 20 skills"),
    ("interests", "ab", b"at least 3 characters"),
    ("interests", "x" * 501, b"at most 500 characters"),
    ("experience_summary", "asdfgh qwerty zxcvb", b"random characters"),
    ("experience_summary", "a" * 1501, b"at most 1500 characters"),
])
def test_profile_rejects_bad_input_and_saves_nothing(student_client, fake_db, field, value, message):
    resp = student_client.post("/student/profile", data={**VALID, field: value})
    assert resp.status_code == 400
    assert message in resp.data
    assert fake_db["profiles"][1].university is None


def test_profile_cleans_values_before_saving(student_client, fake_db):
    data = {**VALID, "university": "  Zewail    City ", "skills": "python, SQL , Python, figma"}
    resp = student_client.post("/student/profile", data=data, follow_redirects=True)
    assert b"Your profile was saved" in resp.data
    profile = fake_db["profiles"][1]
    assert profile.university == "Zewail City"
    assert profile.skills == "Python, SQL, Figma"


def test_profile_optional_fields_can_stay_empty():
    data = {**VALID, "skills": "", "interests": "", "experience_summary": ""}
    cleaned, errors = validate_student_profile(data)
    assert errors == {}
    assert cleaned["graduation_year"] == 2027


def test_profile_form_has_html_constraints(student_client):
    html = student_client.get("/student/profile").data
    assert b'maxlength="60"' in html and b'minlength="2"' in html
    assert b'type="number"' in html and b'min="' in html
    assert b'maxlength="1500"' in html


@pytest.mark.parametrize("note,message", [
    ("x" * 256, b"at most 255 characters"),
    ("<script>alert(1)</script>", b"plain text"),
    ("12345", b"must contain words"),
])
def test_reject_reason_is_validated(admin_client, admin_db, note, message):
    resp = admin_client.post("/admin/employers/1/reject", data={"note": note}, follow_redirects=True)
    assert message in resp.data
    assert admin_db["profiles_by_id"][1].verification_status == "pending"
    assert admin_db["actions"] == []


def test_reject_reason_is_trimmed(admin_client, admin_db):
    admin_client.post("/admin/employers/1/reject", data={"note": "  Missing   company details  "})
    assert admin_db["actions"][0]["action_note"] == "Missing company details"


def test_account_search_is_capped(admin_client):
    resp = admin_client.get("/admin/accounts?q=" + "a" * 500)
    assert resp.status_code == 200
    assert ("a" * 101).encode() not in resp.data


def test_login_rejects_oversized_input(client):
    client.post("/register", data=register_data())
    resp = sign_in(client, "sara@example.com", TEST_PASSWORD + "x" * 200)
    assert resp.status_code == 401
    resp = sign_in(client, "a" * 200 + "@example.com")
    assert resp.status_code == 401


@pytest.mark.parametrize("email", [
    "sara@gmail.com", "sara.ali@zewailcity.edu.eg", "hr@brightworks.com",
    "sara+jobs@gmail.com", "ahmed_99@company.org",
])
def test_email_accepts_provider_and_organization_addresses(email):
    from app.utils.validators import validate_email
    assert validate_email(email)[1] is None


@pytest.mark.parametrize("email,message", [
    ("1sara@gmail.com", "start with a letter"),
    ("_sara@gmail.com", "start with a letter"),
    ("sara._ali@gmail.com", "two symbols in a row"),
    ("sara-@gmail.com", "end with a symbol"),
    ("sara@123.com", "real provider or organization name"),
    ("sara@g.com", "real provider or organization name"),
    ("sara@gmail.comcomcomcom", "valid domain"),
    ("sara@a.b.c.d.com", "valid domain"),
])
def test_email_rejects_bad_format(email, message):
    from app.utils.validators import validate_email
    assert message in validate_email(email)[1]


def test_registration_uses_strict_email(client, fake_db):
    resp = client.post("/register", data=register_data(email="1sara@gmail.com"))
    assert resp.status_code == 400
    assert b"must start with a letter" in resp.data
    assert fake_db["users"] == {}
