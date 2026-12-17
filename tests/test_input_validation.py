from datetime import date, timedelta

from app.utils.constants import (
    ELIGIBILITY_OPTIONS, INDUSTRY_OPTIONS, ORGANIZATION_TYPES,
    SKILLS_MAX_COUNT,
)
from app.utils.validators import (
    validate_app_instructions, validate_city, validate_country,
    validate_deadline, validate_email, validate_eligibility,
    validate_full_name, validate_industry, validate_location,
    validate_long_text, validate_meaningful_text, validate_new_password,
    validate_org_name, validate_org_type, validate_organization_profile,
    validate_opportunity, validate_phone, validate_skills, validate_title,
    validate_url, clean_text,
)

FUTURE = (date.today() + timedelta(days=30)).isoformat()
PAST = (date.today() - timedelta(days=1)).isoformat()

ORG_DESCRIPTION = (
    "We build software tools that help students learn about technology. "
    "Our team works with universities to offer practical training, "
    "mentorship and internships every year."
)
LISTING_DESCRIPTION = (
    "Work with a senior engineer to ship features for our student platform. "
    "You will write Python and SQL, review code, join team planning, and "
    "learn how we test and release each sprint."
)
VALID_ORG = {
    "organization_name": "  Bright  Works  ",
    "description": ORG_DESCRIPTION,
    "industry": "Software & Technology",
    "city": "Cairo",
    "country": "Egypt",
    "organization_type": "National",
    "contact_email": " HR@EXAMPLE.COM ",
    "contact_phone": "+20 100 000 0000",
    "website": "brightworks.example.com",
    "organization_size": "51-200",
}


def test_clean_text_trims_and_collapses():
    assert clean_text("  Bright   Works  ") == "Bright Works"


def test_full_name_rules():
    for good in ("Sara Ali", "O'Brien", "Jean-Luc", "Mary. Jane"):
        assert validate_full_name(good)[1] is None, good
    assert validate_full_name("")[1] == "Full name is required."
    assert "at least 2 characters" in validate_full_name("A")[1]
    assert "at most 60 characters" in validate_full_name("A" * 61)[1]
    assert validate_full_name("Sara2")[1] == "Full name can contain letters only (no numbers)."
    assert "real letters" in validate_full_name("aaaaaa")[1]


def test_email_rules_include_digits_but_not_digits_only():
    cleaned, err = validate_email(" HR2@Brightworks.com ")
    assert err is None and cleaned == "hr2@brightworks.com"
    for bad in ("", "plain", "a@b", "a@b.", "a@.com", "a..b@example.com",
                "a b@example.com", "ab@exa mple.com", "a@example.c"):
        assert validate_email(bad)[1], bad
    assert validate_email("123@example.com")[1] == (
        "Email must include letters before the @ (numbers alone are not allowed)."
    )


def test_new_password_rules_and_messages():
    assert validate_new_password("StrongPass123!") is None
    assert validate_new_password("strongpass123!") == "Password needs an uppercase letter."
    assert validate_new_password("STRONGPASS123!") == "Password needs a lowercase letter."
    assert validate_new_password("StrongPass!!!") == "Password needs a digit."
    assert validate_new_password("StrongPass1") == "Password needs a special character."
    assert "between 8 and 64" in validate_new_password("short")
    assert "must not contain spaces" in validate_new_password("Strong Pass1!")
    assert "email name or full name" in validate_new_password(
        "SaraPass123!", email="sara@example.com"
    )
    assert "too common" in validate_new_password("Password123!")
    assert "must not contain your email name or full name" in validate_new_password(
        "Brightworks123!", full_name="Brightworks Ali"
    )


def test_phone_rules():
    assert validate_phone("", required=False)[1] is None
    assert validate_phone("+20 100 000 0000")[1] is None
    assert validate_phone("123")[1]
    assert validate_phone("abc1234567")[1]
    assert validate_phone("1234567890123456")[1]


def test_url_rules_allow_bare_domains_and_reject_unsafe_urls():
    cleaned, err = validate_url("Brightworks.Example.com/")
    assert err is None and cleaned == "https://brightworks.example.com"
    assert validate_url("https://example.com/path")[1] is None
    assert validate_url("http://example.com?x=1")[1] is None
    for bad in ("ftp://example.com", "javascript:alert(1)", "https://",
                "https://exa mple.com", "https://example", "https://exa..mple.com",
                "http://127.0.0.1", "http://localhost", "https://example.com:8080"):
        _, err = validate_url(bad)
        assert err == "Enter a valid website such as https://www.example.com", bad
    assert validate_url("https://user:pass@example.com")[1] == (
        "Website can't include a username or password."
    )


def test_long_text_messages_name_the_correct_limit():
    _, err = validate_long_text("short", required=True, min_len=10, max_len=100,
                                field_label="Description")
    assert err == "Description must be at least 10 characters."
    _, err = validate_long_text("x" * 101, required=True, min_len=10, max_len=100,
                                field_label="Description")
    assert err == "Description must be at most 100 characters."
    assert validate_long_text("A real description.", required=True, min_len=10,
                              max_len=100, field_label="Description")[1] is None
    assert validate_long_text("<script>x</script>", required=True, min_len=10,
                              max_len=100, field_label="Description")[1]
    assert validate_long_text("aaaaaaaaaaaaaaaa", required=True, min_len=10,
                              max_len=100, field_label="Description")[1]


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
    _, text, err = validate_deadline(FUTURE, required=True, must_be_future=True)
    assert err is None and text == FUTURE
    assert validate_deadline(PAST, required=True, must_be_future=True)[2]
    assert validate_deadline("2026-02-31", required=True, must_be_future=True)[2]
    assert validate_deadline("not-a-date", required=True)[2]
    far = (date.today().replace(year=date.today().year + 3)).isoformat()
    assert validate_deadline(far, required=True, must_be_future=True)[2]


def test_org_name_rules_require_more_letters_than_numbers():
    for good in ("Brightworks", "3M Egypt", "Brightworks 2", "Acme & Co. (EG)"):
        assert validate_org_name(good)[1] is None, good
    assert validate_org_name("23456")[1] == (
        "Organization name must contain more letters than numbers."
    )
    assert validate_org_name("A12345")[1] == (
        "Organization name must contain more letters than numbers."
    )
    assert validate_org_name("A")[1]
    assert validate_org_name("A" * 101)[1]
    assert validate_org_name("Acme <b>")[1]


def test_fixed_option_lists_are_stable():
    assert INDUSTRY_OPTIONS[0] == "Accounting & Consulting"
    assert INDUSTRY_OPTIONS[-1] == "Other (specify)"
    assert ORGANIZATION_TYPES == ("Startup", "National", "International")
    assert "3rd-year students" in ELIGIBILITY_OPTIONS


def test_industry_city_country_and_type_rules():
    assert validate_industry("Software & Technology")[1] is None
    assert validate_industry("Technology")[1] == "Choose a valid industry."
    assert validate_industry("Technology", legacy="Technology")[1] is None
    cleaned, err = validate_industry("Other (specify)",
                                     custom_value="educational technology")
    assert err is None and cleaned == "Educational Technology"
    assert validate_industry("Other (specify)", custom_value="")[1]
    assert validate_industry("Other (specify)", custom_value="Tech 2")[1]

    assert validate_city("Cairo")[1] is None
    assert validate_city("Cairo 2")[1]
    assert validate_city("A")[1]

    assert validate_country("Egypt")[1] is None
    assert validate_country("Nowhere")[1] == "Choose a valid country."
    assert validate_country("Nowhere", legacy="Nowhere")[1] is None

    assert validate_org_type("Startup")[1] is None
    assert validate_org_type("Enterprise")[1] == "Choose a valid organization type."


def test_meaningful_text_heuristics_and_relevance_messages():
    _, err = validate_meaningful_text(
        ORG_DESCRIPTION, min_chars=50, max_chars=1500, min_words=10,
        require_relevance=True, kind="organization",
        industry="Software & Technology", org_name="Brightworks",
    )
    assert err is None
    _, err = validate_meaningful_text(
        "too short", min_chars=50, max_chars=1500, min_words=10,
        require_relevance=True, kind="organization",
        industry="Software & Technology", org_name="Brightworks",
    )
    assert err == "Description must be at least 50 characters."
    _, err = validate_meaningful_text(
        "asdf qwer zxcv poiu lkjh mnbv asdf qwer zxcv poiu lkjh mnbv",
        min_chars=50, max_chars=1500, min_words=10,
        require_relevance=True, kind="organization",
        industry="Software & Technology", org_name="Brightworks",
    )
    assert "random characters" in err
    _, err = validate_meaningful_text(
        "We sell blue chairs and red tables for offices across the city every year.",
        min_chars=50, max_chars=1500, min_words=10,
        require_relevance=True, kind="organization",
        industry="Software & Technology", org_name="Brightworks",
    )
    assert err == (
        "Describe what Brightworks does in Software & Technology "
        "(for example your services, products, clients or mission)."
    )
    _, err = validate_meaningful_text(
        "short", min_chars=50, max_chars=5000, min_words=10,
        label="Description", require_relevance=True, kind="listing",
        role_title="Software Engineering Intern", skills="Python, SQL",
    )
    assert err == "Description must be at least 50 characters."


def test_skills_rules_accept_catalog_and_custom_skills():
    cleaned, err = validate_skills("Python, SQL, C++, C#, .NET, CI/CD", required=True)
    assert err is None
    for token in ("C++", "C#", ".NET", "CI/CD"):
        assert token in cleaned
    cleaned, err = validate_skills("Python, python, SQL", required=True)
    assert err is None and cleaned == "Python, SQL"
    assert validate_skills("", required=True)[1]
    assert validate_skills("", required=False)[1] is None
    assert "empty item" in validate_skills("Python,,SQL", required=True)[1]
    assert validate_skills("Python, <script>, SQL", required=True)[1]
    assert validate_skills(", ".join(f"Skill{i}" for i in range(SKILLS_MAX_COUNT + 1)),
                           required=True)[1]


def test_eligibility_rules_keep_legacy_text_but_reject_forged_values():
    assert validate_eligibility("3rd-year students")[1] is None
    assert validate_eligibility("", required=False)[1] is None
    assert validate_eligibility("", required=True)[1] == "Eligibility is required to publish."
    legacy = "3rd- or 4th-year Computer Science students."
    assert validate_eligibility(legacy)[1]
    assert validate_eligibility(legacy, legacy=legacy)[1] is None


def test_application_instructions_are_optional_but_meaningful_when_present():
    assert validate_app_instructions("")[1] is None
    assert validate_app_instructions(
        "Send your CV and a short cover letter through the portal."
    )[1] is None
    assert validate_app_instructions("Apply here.")[1]
    assert "random characters" in validate_app_instructions(
        "zzz xxx yyy qqq zzz xxx yyy qqq"
    )[1]


def test_validate_org_profile_whitelists_cleans_and_computes_location():
    cleaned, errors = validate_organization_profile(
        {**VALID_ORG, "status": "approved", "employer_id": 999}
    )
    assert not errors
    assert cleaned["organization_name"] == "Bright Works"
    assert cleaned["contact_email"] == "hr@example.com"
    assert cleaned["industry"] == "Software & Technology"
    assert cleaned["location"] == "Cairo, Egypt"
    assert "status" not in cleaned and "employer_id" not in cleaned


def test_validate_org_profile_accepts_legacy_industry_when_unchanged():
    cleaned, errors = validate_organization_profile(
        {**VALID_ORG, "industry": "Technology"},
        legacy={"industry": "Technology"},
    )
    assert not errors and cleaned["industry"] == "Technology"


def test_validate_opportunity_publish_rules():
    base = {
        "title": "Software Engineering Intern",
        "description": LISTING_DESCRIPTION,
        "type": "internship",
        "location": "Cairo, Egypt",
        "remote_status": "on_site",
        "required_skills": "Python, SQL",
        "eligibility": "3rd-year students",
        "application_instructions": "Send your CV and a short cover letter through the portal.",
        "deadline": FUTURE,
    }
    _, errors = validate_opportunity(base, require_publish_fields=True,
                                     require_future_deadline=True)
    assert not errors
    _, errors = validate_opportunity({**base, "title": "12345"},
                                     require_publish_fields=True,
                                     require_future_deadline=True)
    assert "title" in errors
    _, errors = validate_opportunity({**base, "deadline": PAST},
                                     require_publish_fields=True,
                                     require_future_deadline=True)
    assert "deadline" in errors
    _, errors = validate_opportunity({**base, "type": "volunteer"},
                                     require_publish_fields=True,
                                     require_future_deadline=True)
    assert "type" in errors
    _, errors = validate_opportunity({**base, "eligibility": "Anyone"},
                                     require_publish_fields=True,
                                     require_future_deadline=True)
    assert "eligibility" in errors
    _, errors = validate_opportunity({"title": "Draft only"},
                                     require_publish_fields=False)
    assert not errors
