from ..db import get_db
from ..utils.constants import (
    CITY_MAX, CONTACT_PHONE_FIELD_MAX, COUNTRY_MAX, EMAIL_MAX, INDUSTRY_MAX,
    LOCATION_MAX, ORG_DESC_MAX, ORG_NAME_MAX, ORG_SIZE_FIELD_MAX,
    ORG_TYPE_FIELD_MAX, SIZE_OPTIONS, WEBSITE_MAX,
)
from ..utils.validators import validate_organization_profile, validate_url

# Keep legacy names used by templates/tests where possible
TEXT_LIMITS = {
    "organization_name": ORG_NAME_MAX,
    "description": ORG_DESC_MAX,
    "industry": INDUSTRY_MAX,
    "city": CITY_MAX,
    "country": COUNTRY_MAX,
    "location": LOCATION_MAX,
    "contact_email": EMAIL_MAX,
    "contact_phone": CONTACT_PHONE_FIELD_MAX,
    "website": WEBSITE_MAX,
    "organization_size": ORG_SIZE_FIELD_MAX,
    "organization_type": ORG_TYPE_FIELD_MAX,
}
REQUIRED_FIELDS = {
    "organization_name": "Organization name",
    "description": "Description",
    "industry": "Industry",
    "city": "City",
    "country": "Country",
    "organization_type": "Organization type",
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
    _, err = validate_url(value, required=False)
    return err is None


class EmployerProfile:
    def __init__(self, employer_profile_id, user_id, organization_name,
                 description=None, industry=None, location=None,
                 contact_email=None, contact_phone=None,
                 website=None, organization_size=None,
                 verification_status="pending", created_at=None, updated_at=None,
                 city=None, country=None, organization_type=None):
        # New columns are last so positional construction in tests/teammate code
        # keeps working with older rows.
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
        self.city = city
        self.country = country
        self.organization_type = organization_type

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
            "city": self.city,
            "country": self.country,
            "organization_type": self.organization_type,
            "website": self.website,
            "organization_size": self.organization_size,
            "contact_email": self.contact_email,
            "contact_phone": self.contact_phone,
        }

    @staticmethod
    def clean(data, *, legacy=None):
        cleaned, errors = validate_organization_profile(data, legacy=legacy)
        # store optional empties as None (form-only keys are left untouched)
        for key in ("description", "industry", "location", "city", "country",
                    "organization_type", "contact_email", "contact_phone",
                    "website", "organization_size"):
            if cleaned.get(key) == "":
                cleaned[key] = None
        return cleaned, errors

    @staticmethod
    def validate(data, *, legacy=None):
        _, errors = EmployerProfile.clean(data, legacy=legacy)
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
               website=None, organization_size=None, city=None, country=None,
               organization_type=None):
        db = get_db()
        with db.cursor() as cur:
            cur.execute(
                "INSERT INTO employer_profiles (user_id, organization_name, description, "
                "industry, location, contact_email, contact_phone, website, "
                "organization_size, city, country, organization_type) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                (user_id, organization_name, description, industry, location,
                 contact_email, contact_phone, website, organization_size,
                 city, country, organization_type),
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
               contact_email, contact_phone, website, organization_size,
               city=None, country=None, organization_type=None):
        # verification_status is deliberately not updated: editing a profile
        # must never change approval.
        db = get_db()
        with db.cursor() as cur:
            cur.execute(
                "UPDATE employer_profiles SET organization_name = %s, description = %s, "
                "industry = %s, location = %s, contact_email = %s, contact_phone = %s, "
                "website = %s, organization_size = %s, city = %s, country = %s, "
                "organization_type = %s WHERE user_id = %s",
                (organization_name, description, industry, location, contact_email,
                 contact_phone, website, organization_size, city, country,
                 organization_type, user_id),
            )
        db.commit()
