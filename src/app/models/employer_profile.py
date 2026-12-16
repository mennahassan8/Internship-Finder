import re
from urllib.parse import urlparse

from ..db import get_db

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

# SRS FR-07 + the team's agreed required set.
REQUIRED_FIELDS = {
    "organization_name": "Organization name",
    "description": "Description",
    "industry": "Industry",
    "location": "Location",
    "contact_email": "Contact email",
}
FIELD_LABELS = {
    **REQUIRED_FIELDS,
    "website": "Website",
    "organization_size": "Organization size",
    "contact_phone": "Contact phone",
}
TEXT_LIMITS = {
    "organization_name": 150,
    "description": 5000,
    "industry": 100,
    "location": 120,
    "contact_email": 120,
    "contact_phone": 30,
    "website": 255,
    "organization_size": 30,
}
SIZE_OPTIONS = ("1–10", "11–50", "51–200", "201–500", "501–1000", "1000+")
VERIFICATION_LABELS = {
    "pending": "Pending approval",
    "approved": "Approved",
    "rejected": "Rejected",
}
VERIFICATION_BADGES = {
    "pending": "badge-submitted",
    "approved": "badge-accepted",
    "rejected": "badge-rejected",
}


def _is_valid_website(value):
    if not value or len(value) > TEXT_LIMITS["website"]:
        return False
    parsed = urlparse(value)
    return (parsed.scheme in ("http", "https")
            and bool(parsed.netloc)
            and "." in parsed.netloc
            and " " not in value)


class EmployerProfile:
    def __init__(self, employer_profile_id, user_id, organization_name,
                 description=None, industry=None, location=None,
                 contact_email=None, contact_phone=None,
                 website=None, organization_size=None,
                 verification_status="pending", created_at=None, updated_at=None):
        self.employer_profile_id = employer_profile_id
        self.user_id = user_id
        self.organization_name = organization_name
        self.description = description
        self.industry = industry
        self.location = location
        self.contact_email = contact_email
        self.contact_phone = contact_phone
        self.website = website
        self.organization_size = organization_size
        self.verification_status = verification_status
        self.created_at = created_at
        self.updated_at = updated_at

    def is_approved(self):
        return self.verification_status == "approved"

    def verification_label(self):
        return VERIFICATION_LABELS.get(self.verification_status,
                                       (self.verification_status or "pending").title())

    def verification_badge_class(self):
        return VERIFICATION_BADGES.get(self.verification_status, "badge-submitted")

    def missing_required_fields(self):
        return [label for field, label in REQUIRED_FIELDS.items()
                if not getattr(self, field)]

    def public_data(self):
        """Organization fields safe to show next to published listings."""
        return {
            "employer_profile_id": self.employer_profile_id,
            "organization_name": self.organization_name,
            "description": self.description,
            "industry": self.industry,
            "location": self.location,
            "website": self.website,
            "organization_size": self.organization_size,
            "contact_email": self.contact_email,
            "contact_phone": self.contact_phone,
        }

    @staticmethod
    def validate(data):
        errors = {}
        for field, label in REQUIRED_FIELDS.items():
            if not (data.get(field) or "").strip():
                errors[field] = f"{label} is required."

        for field, limit in TEXT_LIMITS.items():
            value = (data.get(field) or "").strip()
            if len(value) > limit:
                errors[field] = (
                    f"{FIELD_LABELS[field]} must be at most {limit} characters."
                )

        email = (data.get("contact_email") or "").strip()
        if email and "contact_email" not in errors and not EMAIL_PATTERN.match(email):
            errors["contact_email"] = "Enter a valid contact email address."

        website = (data.get("website") or "").strip()
        if website and "website" not in errors and not _is_valid_website(website):
            errors["website"] = (
                "Enter a valid website starting with http:// or https://."
            )
        return errors

    @staticmethod
    def find_by_user_id(user_id):
        db = get_db()
        with db.cursor() as cur:
            cur.execute("SELECT * FROM employer_profiles WHERE user_id = %s", (user_id,))
            row = cur.fetchone()
        return EmployerProfile(**row) if row else None

    @staticmethod
    def find_by_id(employer_profile_id):
        db = get_db()
        with db.cursor() as cur:
            cur.execute(
                "SELECT * FROM employer_profiles WHERE employer_profile_id = %s",
                (employer_profile_id,),
            )
            row = cur.fetchone()
        return EmployerProfile(**row) if row else None

    @staticmethod
    def create(user_id, organization_name, description=None, industry=None,
               location=None, contact_email=None, contact_phone=None,
               website=None, organization_size=None):
        db = get_db()
        with db.cursor() as cur:
            cur.execute(
                "INSERT INTO employer_profiles (user_id, organization_name, description, "
                "industry, location, contact_email, contact_phone, website, "
                "organization_size) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
                (user_id, organization_name, description, industry, location,
                 contact_email, contact_phone, website, organization_size),
            )
            new_id = cur.lastrowid
        db.commit()
        return new_id

    @staticmethod
    def list_pending():
        db = get_db()
        with db.cursor() as cur:
            cur.execute(
                "SELECT ep.*, u.full_name AS contact_name, u.email AS account_email "
                "FROM employer_profiles ep JOIN users u ON u.user_id = ep.user_id "
                "WHERE ep.verification_status = 'pending' "
                "ORDER BY ep.created_at, ep.employer_profile_id"
            )
            return cur.fetchall()

    @staticmethod
    def set_verification(employer_profile_id, status):
        if status not in VERIFICATION_LABELS:
            raise ValueError(status)
        db = get_db()
        with db.cursor() as cur:
            cur.execute(
                "UPDATE employer_profiles SET verification_status = %s "
                "WHERE employer_profile_id = %s",
                (status, employer_profile_id),
            )
        db.commit()

    @staticmethod
    def create_pending(user_id, organization_name):
        """Hook for registration: start an employer with a pending profile."""
        return EmployerProfile.create(user_id, organization_name)

    @staticmethod
    def update(user_id, organization_name, description, industry, location,
               contact_email, contact_phone, website, organization_size):
        # verification_status is deliberately not updated: editing a profile
        # must never change approval.
        db = get_db()
        with db.cursor() as cur:
            cur.execute(
                "UPDATE employer_profiles SET organization_name = %s, description = %s, "
                "industry = %s, location = %s, contact_email = %s, contact_phone = %s, "
                "website = %s, organization_size = %s WHERE user_id = %s",
                (organization_name, description, industry, location, contact_email,
                 contact_phone, website, organization_size, user_id),
            )
        db.commit()
