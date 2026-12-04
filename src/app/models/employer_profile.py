from urllib.parse import urlparse

from ..db import get_db

REQUIRED_FIELDS = {
    "organization_name": "Organization name",
    "website": "Website",
    "industry": "Industry",
    "description": "About the organization",
}
FIELD_LABELS = {**REQUIRED_FIELDS, "organization_size": "Organization size"}
TEXT_LIMITS = {
    "organization_name": 150,
    "website": 255,
    "industry": 100,
    "organization_size": 30,
    "description": 5000,
}
SIZE_OPTIONS = ("1–10", "11–50", "51–200", "201–500", "501–1000", "1000+")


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

    def missing_required_fields(self):
        missing = []
        for field, label in REQUIRED_FIELDS.items():
            if not getattr(self, field):
                missing.append(label)
        return missing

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
    def create(user_id, organization_name, website=None, industry=None,
               organization_size=None, description=None):
        db = get_db()
        with db.cursor() as cur:
            cur.execute(
                "INSERT INTO employer_profiles (user_id, organization_name, website, "
                "industry, organization_size, description) "
                "VALUES (%s, %s, %s, %s, %s, %s)",
                (user_id, organization_name, website, industry,
                 organization_size, description),
            )
            new_id = cur.lastrowid
        db.commit()
        return new_id

    @staticmethod
    def create_pending(user_id, organization_name):
        """Hook for registration: start an employer with a pending profile."""
        return EmployerProfile.create(user_id, organization_name)

    @staticmethod
    def update(user_id, organization_name, website, industry,
               organization_size, description):
        # verification_status, location and contact details are deliberately
        # left untouched: editing the profile must never change approval.
        db = get_db()
        with db.cursor() as cur:
            cur.execute(
                "UPDATE employer_profiles SET organization_name = %s, website = %s, "
                "industry = %s, organization_size = %s, description = %s "
                "WHERE user_id = %s",
                (organization_name, website, industry, organization_size,
                 description, user_id),
            )
        db.commit()
