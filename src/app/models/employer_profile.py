from ..db import get_db
from ..utils.validators import (
    EMAIL_MAX, SIZE_OPTIONS,
    clean_text, validate_organization_profile,
)

# Keep legacy names used by templates/tests where possible
TEXT_LIMITS = {
    "organization_name": 100,
    "description": 1000,
    "industry": 60,
    "location": 100,
    "contact_email": EMAIL_MAX,
    "contact_phone": 40,
    "website": 255,
    "organization_size": 30,
}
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
    from ..utils.validators import validate_url
    _, err = validate_url(value, required=False)
    return err is None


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
    def clean(data):
        cleaned, errors = validate_organization_profile(data)
        # store optional empties as None
        for key in ("description", "industry", "location", "contact_email",
                    "contact_phone", "website", "organization_size"):
            if cleaned.get(key) == "":
                cleaned[key] = None
        return cleaned, errors

    @staticmethod
    def validate(data):
        _, errors = EmployerProfile.clean(data)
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
