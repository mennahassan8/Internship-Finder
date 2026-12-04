import pytest

from app.models.employer_profile import EmployerProfile
from app.models.user import User

PROFILE = {
    "organization_name": "Brightworks",
    "website": "https://brightworks.example.com",
    "industry": "Technology",
    "organization_size": "51–200",
    "description": "We build tools that help students learn.",
}


@pytest.fixture
def employer_profiles(monkeypatch):
    """In-memory stand-in for the employer_profiles table."""
    rows = {}

    def find_by_user_id(user_id):
        return rows.get(user_id)

    def find_by_id(employer_profile_id):
        return next((p for p in rows.values()
                     if p.employer_profile_id == employer_profile_id), None)

    def create(user_id, organization_name, website=None, industry=None,
               organization_size=None, description=None):
        pid = len(rows) + 1
        rows[user_id] = EmployerProfile(
            employer_profile_id=pid, user_id=user_id,
            organization_name=organization_name, website=website, industry=industry,
            organization_size=organization_size, description=description,
        )
        return pid

    def update(user_id, organization_name, website, industry,
               organization_size, description):
        profile = rows[user_id]
        profile.organization_name = organization_name
        profile.website = website
        profile.industry = industry
        profile.organization_size = organization_size
        profile.description = description

    monkeypatch.setattr(EmployerProfile, "find_by_user_id", staticmethod(find_by_user_id))
    monkeypatch.setattr(EmployerProfile, "find_by_id", staticmethod(find_by_id))
    monkeypatch.setattr(EmployerProfile, "create", staticmethod(create))
    monkeypatch.setattr(EmployerProfile, "update", staticmethod(update))
    return rows


@pytest.fixture
def employer_client(client, fake_db, employer_profiles):
    user = User(1, "Fedaa Attia", "hr@brightworks.com", "unused-hash",
                "employer", "active")
    fake_db["users"]["hr@brightworks.com"] = user
    with client.session_transaction() as sess:
        sess["user_id"] = user.user_id
        sess["role"] = user.role
        sess["full_name"] = user.full_name
    return client


def _employer_id(fake_db):
    return fake_db["users"]["hr@brightworks.com"].user_id


def _seed_profile(rows, user_id, status="pending"):
    rows[user_id] = EmployerProfile(
        employer_profile_id=len(rows) + 1, user_id=user_id,
        organization_name="Brightworks", website="https://brightworks.example.com",
        industry="Technology", organization_size="51–200",
        description="We build tools that help students learn.",
        verification_status=status,
    )


# ---------- Access control (NFR-02 foundation) ----------

def test_guest_cannot_open_employer_profile(client):
    resp = client.get("/employer/profile")
    assert resp.status_code == 302 and "/login" in resp.headers["Location"]


def test_student_cannot_open_employer_profile(student_client):
    assert student_client.get("/employer/profile").status_code == 403


# ---------- FR-07 Organization profile ----------

def test_employer_profile_page_shows_required_fields(employer_client):
    resp = employer_client.get("/employer/profile")
    assert resp.status_code == 200
    assert b"Organization profile" in resp.data
    assert b"Organization name" in resp.data
    assert b"Website" in resp.data
    assert b"Industry" in resp.data
    assert b"About the organization" in resp.data
    assert b"Save changes" in resp.data


def test_save_creates_pending_profile(employer_client, employer_profiles, fake_db):
    resp = employer_client.post("/employer/profile", data=PROFILE, follow_redirects=True)
    assert b"Organization profile saved" in resp.data
    profile = employer_profiles[_employer_id(fake_db)]
    assert profile.organization_name == "Brightworks"
    assert profile.website == "https://brightworks.example.com"
    assert profile.verification_status == "pending"


def test_save_updates_profile_without_changing_approval(
        employer_client, employer_profiles, fake_db):
    user_id = _employer_id(fake_db)
    _seed_profile(employer_profiles, user_id, status="approved")

    resp = employer_client.post(
        "/employer/profile",
        data={**PROFILE, "organization_name": "Brightworks Labs"},
    )
    assert resp.status_code == 302
    assert employer_profiles[user_id].organization_name == "Brightworks Labs"
    assert employer_profiles[user_id].verification_status == "approved"


def test_organization_size_is_optional(employer_client, employer_profiles, fake_db):
    resp = employer_client.post("/employer/profile", data={**PROFILE, "organization_size": ""})
    assert resp.status_code == 302
    assert employer_profiles[_employer_id(fake_db)].organization_size is None


@pytest.mark.parametrize("field,message", [
    ("organization_name", b"Organization name is required"),
    ("website", b"Website is required"),
    ("industry", b"Industry is required"),
    ("description", b"About the organization is required"),
])
def test_missing_required_profile_field_is_rejected(
        employer_client, employer_profiles, fake_db, field, message):
    resp = employer_client.post("/employer/profile", data={**PROFILE, field: ""})
    assert resp.status_code == 400
    assert message in resp.data
    assert _employer_id(fake_db) not in employer_profiles


def test_invalid_website_is_rejected(employer_client, employer_profiles, fake_db):
    resp = employer_client.post(
        "/employer/profile", data={**PROFILE, "website": "brightworks.example.com"})
    assert resp.status_code == 400
    assert b"starting with http:// or https://" in resp.data
    assert _employer_id(fake_db) not in employer_profiles


def test_too_long_organization_size_is_rejected(employer_client, employer_profiles):
    resp = employer_client.post(
        "/employer/profile", data={**PROFILE, "organization_size": "x" * 31})
    assert resp.status_code == 400
    assert b"Organization size must be at most 30 characters" in resp.data


def test_profile_validation_accepts_valid_data():
    assert EmployerProfile.validate(PROFILE) == {}
