from ..db import get_db


class EmployerProfile:
    def __init__(self, employer_profile_id, user_id, organization_name,
                 description=None, industry=None, location=None,
                 contact_email=None, contact_phone=None,
                 verification_status="pending", created_at=None, updated_at=None):
        self.employer_profile_id = employer_profile_id
        self.user_id = user_id
        self.organization_name = organization_name
        self.description = description
        self.industry = industry
        self.location = location
        self.contact_email = contact_email
        self.contact_phone = contact_phone
        self.verification_status = verification_status
        self.created_at = created_at
        self.updated_at = updated_at

    def is_approved(self):
        return self.verification_status == "approved"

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
               location=None, contact_email=None, contact_phone=None):
        db = get_db()
        with db.cursor() as cur:
            cur.execute(
                "INSERT INTO employer_profiles (user_id, organization_name, description, "
                "industry, location, contact_email, contact_phone) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s)",
                (user_id, organization_name, description, industry,
                 location, contact_email, contact_phone),
            )
            new_id = cur.lastrowid
        db.commit()
        return new_id

    @staticmethod
    def update(user_id, organization_name, description, industry,
               location, contact_email, contact_phone):
        db = get_db()
        with db.cursor() as cur:
            cur.execute(
                "UPDATE employer_profiles SET organization_name=%s, description=%s, "
                "industry=%s, location=%s, contact_email=%s, contact_phone=%s "
                "WHERE user_id=%s",
                (organization_name, description, industry, location,
                 contact_email, contact_phone, user_id),
            )
        db.commit()