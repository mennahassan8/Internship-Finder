from datetime import date, datetime, timedelta

import pytest

from app.models.employer_profile import EmployerProfile
from app.models.opportunity import Opportunity
from app.models.user import User

PROFILE = {
    "organization_name": "Brightworks",
    "description": (
        "We build software tools that help students learn about technology. "
        "Our team works with universities to offer practical training, "
        "mentorship and internships every year."
    ),
    "industry": "Software & Technology",
    "city": "Cairo",
    "country": "Egypt",
    "organization_type": "National",
    "location": "Cairo, Egypt",  # legacy field kept for backwards compatibility
    "contact_email": "hr@brightworks.com",
    "contact_phone": "+20 100 000 0000",
    "website": "https://brightworks.example.com",
    "organization_size": "51-200",
}

FUTURE = (date.today() + timedelta(days=30)).isoformat()
PAST = (date.today() - timedelta(days=1)).isoformat()

LISTING = {
    "title": "Software Engineering Intern",
    "description": (
        "Work with a senior engineer to ship features for our student platform. "
        "You will write Python and SQL, review code, join team planning, and "
        "learn how we test and release each sprint."
    ),
    "type": "internship",
    "location": "Cairo, Egypt",
    "remote_status": "on_site",
    "required_skills": "Python, SQL",
    "eligibility": "3rd-year students",
    "application_instructions": "Apply through the ICP portal with your CV.",
    "deadline": FUTURE,
}


# ---------- in-memory stand-ins (no real database) ----------

@pytest.fixture
def employer_profiles(monkeypatch):
    rows = {}

    def find_by_user_id(user_id):
        return rows.get(user_id)

    def find_by_id(employer_profile_id):
        return next((p for p in rows.values()
                     if p.employer_profile_id == employer_profile_id), None)

    def create(user_id, organization_name, description=None, industry=None,
               location=None, contact_email=None, contact_phone=None,
               website=None, organization_size=None, city=None, country=None,
               organization_type=None):
        pid = len(rows) + 1
        rows[user_id] = EmployerProfile(
            employer_profile_id=pid, user_id=user_id,
            organization_name=organization_name, description=description,
            industry=industry, location=location, contact_email=contact_email,
            contact_phone=contact_phone, website=website,
            organization_size=organization_size, city=city, country=country,
            organization_type=organization_type,
        )
        return pid

    def update(user_id, organization_name, description=None, industry=None,
               location=None, contact_email=None, contact_phone=None,
               website=None, organization_size=None, city=None, country=None,
               organization_type=None):
        profile = rows[user_id]
        profile.organization_name = organization_name
        profile.description = description
        profile.industry = industry
        profile.location = location
        profile.contact_email = contact_email
        profile.contact_phone = contact_phone
        profile.website = website
        profile.organization_size = organization_size
        profile.city = city
        profile.country = country
        profile.organization_type = organization_type

    monkeypatch.setattr(EmployerProfile, "find_by_user_id", staticmethod(find_by_user_id))
    monkeypatch.setattr(EmployerProfile, "find_by_id", staticmethod(find_by_id))
    monkeypatch.setattr(EmployerProfile, "create", staticmethod(create))
    monkeypatch.setattr(EmployerProfile, "update", staticmethod(update))
    return rows


@pytest.fixture
def opportunities(monkeypatch):
    rows = {}
    counter = {"next": 1}

    def create_draft(employer_profile_id, title, description=None, type=None,
                     location=None, remote_status=None, eligibility=None,
                     required_skills=None, application_instructions=None,
                     deadline=None):
        oid = counter["next"]
        counter["next"] += 1
        rows[oid] = Opportunity(
            opportunity_id=oid, employer_profile_id=employer_profile_id,
            title=title, description=description, type=type, location=location,
            remote_status=remote_status, eligibility=eligibility,
            required_skills=required_skills,
            application_instructions=application_instructions,
            deadline=deadline, status="draft",
        )
        return oid

    def find_by_id(opportunity_id):
        return rows.get(opportunity_id)

    def list_by_employer(employer_profile_id):
        return [o for o in rows.values()
                if o.employer_profile_id == employer_profile_id
                and o.status != "archived"]

    def list_archived_by_employer(employer_profile_id):
        return [o for o in rows.values()
                if o.employer_profile_id == employer_profile_id
                and o.status == "archived"]

    def update(self, title, description=None, type=None, location=None,
               remote_status=None, eligibility=None, required_skills=None,
               application_instructions=None, deadline=None):
        self.title = title
        self.description = description
        self.type = type
        self.location = location
        self.remote_status = remote_status
        self.eligibility = eligibility
        self.required_skills = required_skills
        self.application_instructions = application_instructions
        self.deadline = deadline

    def publish(self):
        self.status = "published"
        self.published_at = datetime.now()

    def set_status(self, status):
        self.status = status

    monkeypatch.setattr(Opportunity, "create_draft", staticmethod(create_draft))
    monkeypatch.setattr(Opportunity, "find_by_id", staticmethod(find_by_id))
    monkeypatch.setattr(Opportunity, "list_by_employer", staticmethod(list_by_employer))
    monkeypatch.setattr(Opportunity, "list_archived_by_employer",
                        staticmethod(list_archived_by_employer))
    monkeypatch.setattr(Opportunity, "update", update)
    monkeypatch.setattr(Opportunity, "publish", publish)
    monkeypatch.setattr(Opportunity, "set_status", set_status)
    return rows


def _sign_in(client, user):
    with client.session_transaction() as sess:
        sess["user_id"] = user.user_id
        sess["role"] = user.role
        sess["full_name"] = user.full_name


def _make_employer(fake_db, user_id, email, account_status="active"):
    user = User(user_id, f"Employer {user_id}", email, "unused-hash",
                "employer", account_status)
    fake_db["users"][email] = user
    return user


def _seed_profile(rows, user_id, status="approved"):
    rows[user_id] = EmployerProfile(
        employer_profile_id=user_id, user_id=user_id,
        organization_name="Brightworks",
        description=PROFILE["description"],
        industry=PROFILE["industry"], location="Cairo, Egypt",
        city="Cairo", country="Egypt", organization_type="National",
        contact_email="hr@brightworks.com",
        verification_status=status,
    )
    return rows[user_id]


def _seed_listing(rows, employer_profile_id, **overrides):
    oid = max(rows, default=0) + 1
    data = {
        "opportunity_id": oid,
        "employer_profile_id": employer_profile_id,
        "title": LISTING["title"],
        "description": LISTING["description"],
        "type": LISTING["type"],
        "location": LISTING["location"],
        "remote_status": LISTING["remote_status"],
        "required_skills": LISTING["required_skills"],
        "eligibility": LISTING["eligibility"],
        "application_instructions": LISTING["application_instructions"],
        "deadline": date.today() + timedelta(days=30),
        "status": "draft",
    }
    data.update(overrides)
    rows[oid] = Opportunity(**data)
    return rows[oid]


@pytest.fixture
def employer_client(client, fake_db, employer_profiles, opportunities):
    user = _make_employer(fake_db, 1, "hr@brightworks.com")
    _sign_in(client, user)
    return client


@pytest.fixture
def employer(fake_db):
    return fake_db["users"]["hr@brightworks.com"]


# ---------- access control (NFR-02) ----------

def test_guest_cannot_open_employer_profile(client):
    resp = client.get("/employer/profile")
    assert resp.status_code == 302 and "/login" in resp.headers["Location"]


def test_guest_cannot_open_listing_manager(client):
    resp = client.get("/employer/listings")
    assert resp.status_code == 302 and "/login" in resp.headers["Location"]


def test_student_cannot_open_employer_profile(student_client):
    assert student_client.get("/employer/profile").status_code == 403


def test_student_cannot_open_listing_manager(student_client):
    assert student_client.get("/employer/listings").status_code == 403


# ---------- FR-07 organization profile ----------

def test_employer_profile_page_shows_required_fields(employer_client):
    resp = employer_client.get("/employer/profile")
    assert resp.status_code == 200
    assert b"Organization profile" in resp.data
    assert b"Organization name" in resp.data
    assert b"Industry" in resp.data
    assert b"Location" in resp.data
    assert b"Contact email" in resp.data
    assert b"About the organization" in resp.data
    assert b"Save changes" in resp.data


def test_save_creates_pending_profile(employer_client, employer_profiles, employer):
    resp = employer_client.post("/employer/profile", data=PROFILE, follow_redirects=True)
    assert resp.status_code == 200
    assert b"Organization profile saved" in resp.data
    profile = employer_profiles[employer.user_id]
    assert profile.organization_name == "Brightworks"
    assert profile.location == "Cairo, Egypt"
    assert profile.contact_email == "hr@brightworks.com"
    assert profile.verification_status == "pending"


def test_save_updates_profile_without_changing_approval(
        employer_client, employer_profiles, employer):
    _seed_profile(employer_profiles, employer.user_id, status="approved")

    resp = employer_client.post(
        "/employer/profile",
        data={**PROFILE, "organization_name": "Brightworks Labs"},
    )
    assert resp.status_code == 302
    assert employer_profiles[employer.user_id].organization_name == "Brightworks Labs"
    assert employer_profiles[employer.user_id].verification_status == "approved"


def test_website_and_phone_are_optional(employer_client, employer_profiles, employer):
    resp = employer_client.post(
        "/employer/profile",
        data={**PROFILE, "website": "", "contact_phone": "", "organization_size": ""},
    )
    assert resp.status_code == 302
    profile = employer_profiles[employer.user_id]
    assert profile.website is None
    assert profile.contact_phone is None
    assert profile.organization_size is None


@pytest.mark.parametrize("field,message", [
    ("organization_name", b"Organization name is required"),
    ("description", b"Description is required"),
    ("industry", b"Industry is required"),
    ("city", b"City is required"),
    ("country", b"Country is required"),
    ("organization_type", b"Organization type is required"),
    ("contact_email", b"Contact email is required"),
])
def test_missing_required_profile_field_is_rejected(
        employer_client, employer_profiles, employer, field, message):
    resp = employer_client.post("/employer/profile", data={**PROFILE, field: ""})
    assert resp.status_code == 400
    assert message in resp.data
    assert employer.user_id not in employer_profiles


def test_invalid_contact_email_is_rejected(
        employer_client, employer_profiles, employer):
    resp = employer_client.post(
        "/employer/profile", data={**PROFILE, "contact_email": "not-an-email"})
    assert resp.status_code == 400
    assert b"Enter a valid contact email" in resp.data
    assert employer.user_id not in employer_profiles


def test_invalid_website_is_rejected(employer_client, employer_profiles, employer):
    resp = employer_client.post(
        "/employer/profile", data={**PROFILE, "website": "ftp://brightworks.example.com"})
    assert resp.status_code == 400
    assert b"Enter a valid website such as https://www.example.com" in resp.data
    assert employer.user_id not in employer_profiles


def test_bare_website_domain_is_normalized(employer_client, employer_profiles, employer):
    resp = employer_client.post(
        "/employer/profile", data={**PROFILE, "website": "brightworks.example.com"})
    assert resp.status_code == 302
    assert employer_profiles[employer.user_id].website == "https://brightworks.example.com"


def test_too_long_organization_size_is_rejected(employer_client, employer_profiles):
    resp = employer_client.post(
        "/employer/profile", data={**PROFILE, "organization_size": "x" * 31})
    assert resp.status_code == 400
    # Updated rule: organization size is constrained to the allowed fixed options.
    assert b"Select a valid organization size" in resp.data


def test_profile_validation_accepts_valid_data():
    assert EmployerProfile.validate(PROFILE) == {}


# ---------- FR-09 create draft ----------

def test_listing_manager_lists_only_this_employers_listings(
        employer_client, employer_profiles, opportunities, employer):
    profile = _seed_profile(employer_profiles, employer.user_id)
    _seed_listing(opportunities, profile.employer_profile_id, title="Mine")
    _seed_listing(opportunities, 99, title="Someone else's")

    resp = employer_client.get("/employer/listings")
    assert resp.status_code == 200
    assert b"Mine" in resp.data
    assert b"Someone else" not in resp.data


def test_create_draft_with_title_only(
        employer_client, employer_profiles, opportunities, employer):
    profile = _seed_profile(employer_profiles, employer.user_id)

    resp = employer_client.post(
        "/employer/listings/new", data={"title": "Marketing Intern"},
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert b"Draft saved" in resp.data
    listing = next(iter(opportunities.values()))
    assert listing.title == "Marketing Intern"
    assert listing.status == "draft"
    assert listing.employer_profile_id == profile.employer_profile_id


def test_create_draft_without_title_is_rejected_and_not_stored(
        employer_client, employer_profiles, opportunities, employer):
    _seed_profile(employer_profiles, employer.user_id)

    for title in ("", "   "):
        resp = employer_client.post("/employer/listings/new", data={"title": title})
        assert resp.status_code == 400
        assert b"Title is required" in resp.data
    assert opportunities == {}


def test_create_draft_never_takes_owner_or_status_from_form(
        employer_client, employer_profiles, opportunities, employer):
    profile = _seed_profile(employer_profiles, employer.user_id)

    employer_client.post(
        "/employer/listings/new",
        data={"title": "Sneaky", "status": "published", "employer_profile_id": "999"},
    )
    listing = next(iter(opportunities.values()))
    assert listing.status == "draft"
    assert listing.employer_profile_id == profile.employer_profile_id


def test_editor_shows_every_fr09_field(employer_client, employer_profiles, employer):
    _seed_profile(employer_profiles, employer.user_id)

    resp = employer_client.get("/employer/listings/new")
    assert resp.status_code == 200
    for label in (b"Title", b"Opportunity type", b"Work arrangement", b"Location",
                  b"Application deadline", b"Description", b"Required skills",
                  b"Eligibility", b"Application instructions"):
        assert label in resp.data
    assert b"Save draft" in resp.data
    assert b"Publish" in resp.data


# ---------- FR-10 edit ----------

def test_valid_edit_is_saved(
        employer_client, employer_profiles, opportunities, employer):
    profile = _seed_profile(employer_profiles, employer.user_id)
    listing = _seed_listing(opportunities, profile.employer_profile_id)

    resp = employer_client.post(
        f"/employer/listings/{listing.opportunity_id}/edit",
        data={**LISTING, "title": "Backend Engineering Intern"},
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert b"Listing saved" in resp.data
    assert listing.title == "Backend Engineering Intern"
    assert listing.status == "draft"


def test_edit_rejects_past_deadline_and_keeps_old_data(
        employer_client, employer_profiles, opportunities, employer):
    profile = _seed_profile(employer_profiles, employer.user_id)
    listing = _seed_listing(opportunities, profile.employer_profile_id)

    resp = employer_client.post(
        f"/employer/listings/{listing.opportunity_id}/edit",
        data={**LISTING, "title": "Changed", "deadline": PAST},
    )
    assert resp.status_code == 400
    assert b"Deadline must be in the future" in resp.data
    assert listing.title == "Software Engineering Intern"
    assert listing.deadline == date.today() + timedelta(days=30)


def test_edit_published_keeps_status_and_publication_date(
        employer_client, employer_profiles, opportunities, employer):
    profile = _seed_profile(employer_profiles, employer.user_id)
    published_at = datetime(2026, 1, 5, 9, 0)
    listing = _seed_listing(
        opportunities, profile.employer_profile_id,
        status="published", published_at=published_at,
    )

    resp = employer_client.post(
        f"/employer/listings/{listing.opportunity_id}/edit",
        data={**LISTING, "title": "Published but fixed"},
    )
    assert resp.status_code == 302
    assert listing.title == "Published but fixed"
    assert listing.status == "published"
    assert listing.published_at == published_at


def test_edit_published_requires_publish_fields(
        employer_client, employer_profiles, opportunities, employer):
    profile = _seed_profile(employer_profiles, employer.user_id)
    listing = _seed_listing(opportunities, profile.employer_profile_id,
                            status="published", published_at=datetime.now())

    resp = employer_client.post(
        f"/employer/listings/{listing.opportunity_id}/edit",
        data={**LISTING, "description": ""},
    )
    assert resp.status_code == 400
    assert b"Description is required to publish" in resp.data
    assert listing.description == LISTING["description"]


def test_only_drafts_and_published_listings_are_editable(
        employer_client, employer_profiles, opportunities, employer):
    profile = _seed_profile(employer_profiles, employer.user_id)
    listing = _seed_listing(opportunities, profile.employer_profile_id, status="closed")

    resp = employer_client.get(
        f"/employer/listings/{listing.opportunity_id}/edit", follow_redirects=True)
    assert b"Only drafts and published listings can be edited" in resp.data


# ---------- FR-11 publish ----------

def test_successful_publish(
        employer_client, employer_profiles, opportunities, employer):
    profile = _seed_profile(employer_profiles, employer.user_id)
    listing = _seed_listing(opportunities, profile.employer_profile_id)

    resp = employer_client.post(
        f"/employer/listings/{listing.opportunity_id}/publish",
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert b"Opportunity published" in resp.data
    assert listing.status == "published"
    assert listing.published_at is not None


def test_publish_with_missing_field_stays_draft(
        employer_client, employer_profiles, opportunities, employer):
    profile = _seed_profile(employer_profiles, employer.user_id)
    listing = _seed_listing(
        opportunities, profile.employer_profile_id,
        description=None, type=None, location=None, remote_status=None,
        required_skills=None, eligibility=None,
        application_instructions=None, deadline=None,
    )

    resp = employer_client.post(
        f"/employer/listings/{listing.opportunity_id}/publish")
    assert resp.status_code == 400
    assert b"Description is required to publish" in resp.data
    assert listing.status == "draft"


def test_publish_with_past_deadline_is_rejected(
        employer_client, employer_profiles, opportunities, employer):
    profile = _seed_profile(employer_profiles, employer.user_id)
    listing = _seed_listing(opportunities, profile.employer_profile_id,
                            deadline=date.today() - timedelta(days=5))

    resp = employer_client.post(
        f"/employer/listings/{listing.opportunity_id}/publish")
    assert resp.status_code == 400
    assert b"Deadline must be in the future" in resp.data
    assert listing.status == "draft"


def test_pending_employer_cannot_publish(
        employer_client, employer_profiles, opportunities, employer):
    profile = _seed_profile(employer_profiles, employer.user_id, status="pending")
    listing = _seed_listing(opportunities, profile.employer_profile_id)

    resp = employer_client.post(
        f"/employer/listings/{listing.opportunity_id}/publish",
        follow_redirects=True,
    )
    assert b"not approved" in resp.data
    assert listing.status == "draft"


def test_rejected_employer_cannot_publish(
        employer_client, employer_profiles, opportunities, employer):
    profile = _seed_profile(employer_profiles, employer.user_id, status="rejected")
    listing = _seed_listing(opportunities, profile.employer_profile_id)

    resp = employer_client.post(
        f"/employer/listings/{listing.opportunity_id}/publish",
        follow_redirects=True,
    )
    assert b"not approved" in resp.data
    assert listing.status == "draft"


def test_publishing_a_non_draft_is_rejected(
        employer_client, employer_profiles, opportunities, employer):
    profile = _seed_profile(employer_profiles, employer.user_id)
    listing = _seed_listing(opportunities, profile.employer_profile_id,
                            status="closed")

    resp = employer_client.post(
        f"/employer/listings/{listing.opportunity_id}/publish",
        follow_redirects=True,
    )
    assert b"Only a draft can be published" in resp.data
    assert listing.status == "closed"


# ---------- ownership and suspended accounts ----------

def test_other_employer_cannot_open_or_edit_my_listing(
        employer_client, fake_db, employer_profiles, opportunities, employer):
    profile = _seed_profile(employer_profiles, employer.user_id)
    listing = _seed_listing(opportunities, profile.employer_profile_id)

    other = _make_employer(fake_db, 2, "other@example.com")
    _seed_profile(employer_profiles, other.user_id, status="approved")
    _sign_in(employer_client, other)

    assert employer_client.get(
        f"/employer/listings/{listing.opportunity_id}/edit").status_code == 404
    assert employer_client.post(
        f"/employer/listings/{listing.opportunity_id}/edit",
        data=LISTING).status_code == 404
    assert employer_client.post(
        f"/employer/listings/{listing.opportunity_id}/publish").status_code == 404
    assert listing.title == "Software Engineering Intern"


def test_suspended_employer_cannot_edit_or_publish(
        employer_client, fake_db, employer_profiles, opportunities, employer):
    profile = _seed_profile(employer_profiles, employer.user_id)
    listing = _seed_listing(opportunities, profile.employer_profile_id)

    employer.account_status = "suspended"

    resp = employer_client.post(
        f"/employer/listings/{listing.opportunity_id}/edit", data=LISTING)
    assert resp.status_code == 302 and "/login" in resp.headers["Location"]

    resp = employer_client.post(
        f"/employer/listings/{listing.opportunity_id}/publish")
    assert resp.status_code == 302 and "/login" in resp.headers["Location"]
    assert listing.status == "draft"


# ---------- model validation (pure) ----------

def test_draft_validation_needs_only_title():
    assert Opportunity.validate({"title": "Draft"}) == {}
    assert "title" in Opportunity.validate({"title": "  "})


def test_publish_validation_lists_missing_fields():
    errors = Opportunity.validate(
        {"title": "Draft"}, require_publish_fields=True,
        require_future_deadline=True,
    )
    # application instructions are optional per Phase 5 validation rules;
    # all other publish-required fields must still be present.
    for field in ("description", "type", "remote_status", "location",
                  "required_skills", "eligibility", "deadline"):
        assert field in errors
    assert "application_instructions" not in errors


def test_remote_listing_does_not_need_a_location():
    errors = Opportunity.validate(
        {**LISTING, "location": "", "remote_status": "remote"},
        require_publish_fields=True, require_future_deadline=True,
    )
    assert "location" not in errors


# ---------- Round 2 route checks ----------

def test_profile_ignores_forged_approval_fields(
        employer_client, employer_profiles, employer):
    resp = employer_client.post("/employer/profile", data={
        **PROFILE,
        "status": "approved",
        "verification_status": "approved",
        "employer_id": 999,
    })
    assert resp.status_code == 302
    profile = employer_profiles[employer.user_id]
    assert profile.verification_status == "pending"
    assert profile.employer_profile_id != 999


def test_profile_name_and_website_messages(
        employer_client, employer_profiles, employer):
    resp = employer_client.post(
        "/employer/profile", data={**PROFILE, "organization_name": "23456"})
    assert resp.status_code == 400
    assert b"Organization name must contain more letters than numbers." in resp.data

    resp = employer_client.post("/employer/profile", data={
        **PROFILE, "website": "https://user:pass@example.com",
    })
    assert resp.status_code == 400
    assert b"Website can&#39;t include a username or password." in resp.data
    assert employer.user_id not in employer_profiles


def test_profile_description_names_the_organization_and_industry(
        employer_client, employer_profiles, employer):
    resp = employer_client.post("/employer/profile", data={
        **PROFILE,
        "description": ("We sell blue chairs and red tables for offices across "
                        "the city every year to local companies."),
    })
    assert resp.status_code == 400
    assert (b"Describe what Brightworks does in Software &amp; Technology "
            b"(for example your services, products, clients or mission).") in resp.data


def test_short_listing_description_message(employer_client, employer_profiles,
                                           opportunities, employer):
    profile = _seed_profile(employer_profiles, employer.user_id)
    listing = _seed_listing(opportunities, profile.employer_profile_id,
                            status="published", published_at=datetime.now())

    resp = employer_client.post(
        f"/employer/listings/{listing.opportunity_id}/edit",
        data={**LISTING, "description": "Too short"},
    )
    assert resp.status_code == 400
    assert b"Description must be at least 50 characters" in resp.data
    assert listing.description == LISTING["description"]


def test_repeated_skill_checkbox_values_are_kept(
        employer_client, employer_profiles, opportunities, employer):
    _seed_profile(employer_profiles, employer.user_id)
    resp = employer_client.post("/employer/listings/new", data={
        "title": "Frontend Intern",
        "required_skills": ["Python", "SQL"],
    })
    assert resp.status_code == 302
    listing = next(iter(opportunities.values()))
    assert listing.required_skills == "Python, SQL"


def test_legacy_eligibility_survives_unchanged_edit(
        employer_client, employer_profiles, opportunities, employer):
    profile = _seed_profile(employer_profiles, employer.user_id)
    legacy = "3rd- or 4th-year Computer Science students."
    listing = _seed_listing(opportunities, profile.employer_profile_id,
                            eligibility=legacy)

    resp = employer_client.post(
        f"/employer/listings/{listing.opportunity_id}/edit",
        data={**LISTING, "eligibility": legacy},
    )
    assert resp.status_code == 302
    assert listing.eligibility == legacy

    resp = employer_client.post(
        f"/employer/listings/{listing.opportunity_id}/edit",
        data={**LISTING, "eligibility": "Anyone"},
    )
    assert resp.status_code == 400
    assert b"Choose a valid eligibility option." in resp.data
    assert listing.eligibility == legacy


# ---------- FR-12 Close & FR-13 Archive ----------

def test_close_published_listing_keeps_viewable_and_blocks_new_applications(
        employer_client, fake_db, employer_profiles, opportunities, employer, monkeypatch):
    from app.models.application import Application
    from app.models.cv import CV
    from app.models.student_profile import StudentProfile
    from app.repositories.opportunity_search_repository import OpportunitySearchRepository

    profile = _seed_profile(employer_profiles, employer.user_id)
    listing = _seed_listing(opportunities, profile.employer_profile_id,
                            status="published", published_at=datetime.now())

    def _bundle(opp):
        return {
            "opportunity": opp,
            "organization": {
                "employer_profile_id": profile.employer_profile_id,
                "user_id": employer.user_id,
                "organization_name": profile.organization_name,
            },
        }

    find_public_fn = staticmethod(
        lambda oid: _bundle(opportunities[oid])
        if oid in opportunities and opportunities[oid].status not in ("draft", "archived", "hidden")
        else None
    )
    monkeypatch.setattr(Opportunity, "find_public", find_public_fn)
    monkeypatch.setattr(OpportunitySearchRepository, "find_public", find_public_fn)

    # Seed an existing application before closing
    stu_id = User.register("Maya Chen", "maya@example.com", "StrongPass123!", "student")
    sp_id = StudentProfile.create_empty(stu_id)
    fake_db["applications"][1] = Application(
        application_id=1, student_profile_id=sp_id,
        opportunity_id=listing.opportunity_id, cv_id=None,
        cover_message="Excited to apply", current_status="submitted",
    )

    resp = employer_client.post(
        f"/employer/listings/{listing.opportunity_id}/close",
        follow_redirects=True,
    )
    assert b"Listing closed." in resp.data
    assert listing.status == "closed"

    # Still viewable on public details, marked Closed, and no Apply link
    detail = employer_client.get(f"/opportunities/{listing.opportunity_id}").data
    assert b"Closed" in detail
    assert b"Applications closed" in detail
    assert b"Apply now" not in detail

    # Existing application remains stored and readable
    assert Application.find_by_id(1) is not None
    assert listing.opportunity_id in Application.applied_opportunity_ids(sp_id)

    # New student application is refused by validate_submission
    other_stu = User.register("Omar Adel", "omar@example.com", "StrongPass123!", "student")
    other_sp = StudentProfile.get_by_user(other_stu) or StudentProfile(2, other_stu, "Zewail", "CS", 2027)
    dummy_cv = CV(1, other_sp.student_profile_id, "cv.pdf", "pdf", 1024, "cv/2/1.pdf")
    errors = Application.validate_submission(
        listing, other_sp, dummy_cv, "Please consider me", True, "Omar Adel"
    )
    assert "listing" in errors and "closed" in errors["listing"].lower()


def test_expired_deadline_listing_is_treated_as_closed(
        employer_client, employer_profiles, opportunities, employer, monkeypatch):
    from app.models.application import Application
    from app.models.cv import CV
    from app.models.student_profile import StudentProfile
    from app.repositories.opportunity_search_repository import OpportunitySearchRepository

    profile = _seed_profile(employer_profiles, employer.user_id)
    expired = _seed_listing(
        opportunities, profile.employer_profile_id,
        status="published", published_at=datetime.now(),
        deadline=date.today() - timedelta(days=1),
    )
    assert not expired.is_open()

    find_public_expired = staticmethod(lambda oid: {
        "opportunity": opportunities[oid],
        "organization": {
            "employer_profile_id": profile.employer_profile_id,
            "user_id": employer.user_id,
            "organization_name": profile.organization_name,
        },
    } if oid in opportunities else None)
    monkeypatch.setattr(Opportunity, "find_public", find_public_expired)
    monkeypatch.setattr(OpportunitySearchRepository, "find_public", find_public_expired)
    detail = employer_client.get(f"/opportunities/{expired.opportunity_id}").data
    assert b"Applications closed" in detail
    assert b"Apply now" not in detail

    stu_sp = StudentProfile(1, 99, "Zewail", "CS", 2027)
    dummy_cv = CV(1, 1, "cv.pdf", "pdf", 1024, "cv/1/1.pdf")
    errors = Application.validate_submission(
        expired, stu_sp, dummy_cv, "Note", True, "Maya Chen"
    )
    assert "listing" in errors and "deadline" in errors["listing"].lower()


@pytest.mark.parametrize("bad_status", ["draft", "closed", "archived", "hidden"])
def test_close_refuses_non_published_listing(
        employer_client, employer_profiles, opportunities, employer, bad_status):
    profile = _seed_profile(employer_profiles, employer.user_id)
    listing = _seed_listing(opportunities, profile.employer_profile_id, status=bad_status)

    resp = employer_client.post(
        f"/employer/listings/{listing.opportunity_id}/close",
        follow_redirects=True,
    )
    assert b"Only a published listing can be closed." in resp.data
    assert listing.status == bad_status


def test_close_and_archive_enforce_ownership(
        employer_client, fake_db, employer_profiles, opportunities, employer):
    profile = _seed_profile(employer_profiles, employer.user_id)
    pub = _seed_listing(opportunities, profile.employer_profile_id, status="published")
    closed = _seed_listing(opportunities, profile.employer_profile_id, status="closed")

    other = _make_employer(fake_db, 2, "other@example.com")
    _seed_profile(employer_profiles, other.user_id, status="approved")
    _sign_in(employer_client, other)

    assert employer_client.post(f"/employer/listings/{pub.opportunity_id}/close").status_code == 404
    assert employer_client.post(f"/employer/listings/{closed.opportunity_id}/archive").status_code == 404
    assert pub.status == "published"
    assert closed.status == "closed"


@pytest.mark.parametrize("source_status", ["closed", "draft"])
def test_archive_closed_or_draft_moves_to_archived_tab_and_keeps_applications(
        employer_client, fake_db, employer_profiles, opportunities, employer, source_status):
    from app.models.application import Application

    profile = _seed_profile(employer_profiles, employer.user_id)
    listing = _seed_listing(opportunities, profile.employer_profile_id,
                            title="Archived Role", status=source_status)
    fake_db["applications"][1] = Application(
        application_id=1, student_profile_id=1,
        opportunity_id=listing.opportunity_id, cv_id=None,
        cover_message="Keep me", current_status="submitted",
    )

    resp = employer_client.post(
        f"/employer/listings/{listing.opportunity_id}/archive",
        follow_redirects=True,
    )
    assert b"Listing archived." in resp.data
    assert listing.status == "archived"
    assert Application.find_by_id(1) is not None

    active_page = employer_client.get("/employer/listings").data
    assert b"Archived Role" not in active_page

    archived_page = employer_client.get("/employer/listings?tab=archived").data
    assert b"Archived Role" in archived_page


def test_archive_published_asks_to_close_first_and_refuses_hidden(
        employer_client, employer_profiles, opportunities, employer):
    profile = _seed_profile(employer_profiles, employer.user_id)
    pub = _seed_listing(opportunities, profile.employer_profile_id, status="published")
    hidden = _seed_listing(opportunities, profile.employer_profile_id, status="hidden")

    resp = employer_client.post(
        f"/employer/listings/{pub.opportunity_id}/archive",
        follow_redirects=True,
    )
    assert b"Close this published listing first" in resp.data
    assert pub.status == "published"

    resp_hidden = employer_client.post(
        f"/employer/listings/{hidden.opportunity_id}/archive",
        follow_redirects=True,
    )
    assert b"Only drafts and closed listings can be archived." in resp_hidden.data
    assert hidden.status == "hidden"
