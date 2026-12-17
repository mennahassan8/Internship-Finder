import pytest
from datetime import date, timedelta
from app.utils.validators import (
    validate_email, validate_phone, validate_url, validate_org_name,
    validate_long_text, validate_location, validate_title, validate_skills,
    validate_deadline, validate_organization_profile, validate_opportunity,
    clean_text,
)

FUTURE = (date.today() + timedelta(days=30)).isoformat()
PAST = (date.today() - timedelta(days=1)).isoformat()


def test_clean_text_trims_and_collapses():
    assert clean_text("  Bright   Works  ") == "Bright Works"


def test_org_name_rules():
    assert validate_org_name("Brightworks")[1] is None
    assert validate_org_name("A")[1]
    assert validate_org_name("A"*101)[1]
    assert validate_org_name("12345")[1]
    assert validate_org_name("   ")[1]
    assert validate_org_name("Acme <b>")[1]
    assert validate_org_name("Acme & Co. (EG)")[1] is None


def test_email_rules():
    ok, err = validate_email("HR@Brightworks.com")
    assert err is None and ok == "hr@brightworks.com"
    for bad in ["", "plain", "a@b", "a@b.", "a@.com", "a..b@example.com", "123@example.com", "a b@example.com", "ab@exa mple.com"]:
        _, err = validate_email(bad)
        assert err, bad
    _, err = validate_email("123@example.com")
    assert err


def test_phone_rules():
    assert validate_phone("", required=False)[1] is None
    assert validate_phone("+20 100 000 0000")[1] is None
    assert validate_phone("123")[1]
    assert validate_phone("abc1234567")[1]
    assert validate_phone("1234567890123456")[1]


def test_url_rules():
    assert validate_url("", required=False)[1] is None
    assert validate_url("https://example.com")[1] is None
    assert validate_url("http://example.com/path")[1] is None
    for bad in ["example.com", "javascript:alert(1)", "data:text/html,x", "https://", "https://exa mple.com"]:
        _, err = validate_url(bad)
        assert err, bad


def test_long_text_rules():
    _, err = validate_long_text("This is a valid description.", required=True, min_len=10, max_len=100, field_label="Description")
    assert err is None
    _, err = validate_long_text("short", required=True, min_len=10, max_len=100, field_label="Description")
    assert err
    _, err = validate_long_text("<script>alert(1)</script>", required=True, min_len=10, max_len=100, field_label="Description")
    assert err
    _, err = validate_long_text("aaaaaaaaaaaaaaaa", required=True, min_len=10, max_len=100, field_label="Description")
    assert err
    _, err = validate_long_text("123456789012345", required=True, min_len=10, max_len=100, field_label="Description")
    assert err


def test_location_rules():
    assert validate_location("Cairo, Egypt")[1] is None
    assert validate_location("123")[1]
    assert validate_location("A")[1]
    assert validate_location("Room <1>")[1]


def test_title_rules():
    assert validate_title("Software Engineering Intern")[1] is None
    assert validate_title("SWE")[1] is None
    assert validate_title("AB")[1]
    assert validate_title("12345")[1]
    assert validate_title("Intern <script>")[1]


def test_deadline_rules():
    d, t, err = validate_deadline(FUTURE, required=True, must_be_future=True)
    assert err is None and t == FUTURE
    _, _, err = validate_deadline(PAST, required=True, must_be_future=True)
    assert err
    _, _, err = validate_deadline("2026-02-31", required=True, must_be_future=True)
    assert err
    _, _, err = validate_deadline("not-a-date", required=True)
    assert err
    far = (date.today().replace(year=date.today().year + 3)).isoformat()
    _, _, err = validate_deadline(far, required=True, must_be_future=True)
    assert err


def test_skills_rules():
    s, err = validate_skills("Python, SQL, C++, C#, .NET, CI/CD", required=True)
    assert err is None
    assert "C++" in s and "C#" in s
    _, err = validate_skills("Python, python, SQL", required=True)
    assert err is None  # deduped silently
    s, err = validate_skills("Python, python, SQL", required=True)
    assert s == "Python, SQL"
    _, err = validate_skills("", required=True)
    assert err
    _, err = validate_skills("Python,,SQL", required=True)
    assert err
    _, err = validate_skills(", ".join([f"Skill{i}" for i in range(16)]), required=True)
    assert err


def test_validate_org_profile_whitelists_and_cleans():
    cleaned, errors = validate_organization_profile({
        "organization_name": "  Bright  Works  ",
        "description": "A" * 10 + " real company description.",
        "industry": "Technology",
        "location": "Cairo, Egypt",
        "contact_email": " HR@EXAMPLE.COM ",
        "contact_phone": "+20 100 000 0000",
        "website": "https://brightworks.example.com",
        "organization_size": "51-200",
        "status": "approved", # should be ignored by caller; validator doesn't inject it
        "employer_id": 999,
    })
    assert not errors
    assert cleaned["organization_name"] == "Bright Works"
    assert cleaned["contact_email"] == "hr@example.com"
    assert "status" not in cleaned
    assert "employer_id" not in cleaned


def test_validate_opportunity_publish_rules():
    base = {
        "title": "Software Engineering Intern",
        "description": "A real description with enough detail for students to understand the role.",
        "type": "internship",
        "location": "Cairo, Egypt",
        "remote_status": "on_site",
        "required_skills": "Python, SQL",
        "eligibility": "3rd year students or above.",
        "application_instructions": "Apply through ICP.",
        "deadline": FUTURE,
    }
    cleaned, errors = validate_opportunity(base, require_publish_fields=True, require_future_deadline=True)
    assert not errors
    cleaned, errors = validate_opportunity({**base, "title": "12345"}, require_publish_fields=True, require_future_deadline=True)
    assert "title" in errors
    cleaned, errors = validate_opportunity({**base, "deadline": PAST}, require_publish_fields=True, require_future_deadline=True)
    assert "deadline" in errors
    cleaned, errors = validate_opportunity({**base, "type": "volunteer"}, require_publish_fields=True, require_future_deadline=True)
    assert "type" in errors
    # draft only needs title
    cleaned, errors = validate_opportunity({"title": "Draft only"}, require_publish_fields=False)
    assert not errors
