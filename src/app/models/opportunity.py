from ..db import get_db

STATUSES = ("draft", "published", "closed", "archived", "hidden")
TYPES = ("internship", "full_time", "part_time", "training", "other")
REMOTE_OPTIONS = ("on_site", "remote", "hybrid")


class Opportunity:
    def __init__(self, opportunity_id, employer_profile_id, title, description=None,
                 type=None, location=None, remote_status=None, eligibility=None,
                 required_skills=None, application_instructions=None, deadline=None,
                 status="draft", published_at=None, created_at=None, updated_at=None):
        self.opportunity_id = opportunity_id
        self.employer_profile_id = employer_profile_id
        self.title = title
        self.description = description
        self.type = type
        self.location = location
        self.remote_status = remote_status
        self.eligibility = eligibility
        self.required_skills = required_skills
        self.application_instructions = application_instructions
        self.deadline = deadline
        self.status = status
        self.published_at = published_at
        self.created_at = created_at
        self.updated_at = updated_at

    @staticmethod
    def create_draft(employer_profile_id, title, description=None, type=None,
                     location=None, remote_status=None, eligibility=None,
                     required_skills=None, application_instructions=None, deadline=None):
        db = get_db()
        with db.cursor() as cur:
            cur.execute(
                "INSERT INTO opportunities (employer_profile_id, title, description, type, "
                "location, remote_status, eligibility, required_skills, "
                "application_instructions, deadline, status) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'draft')",
                (employer_profile_id, title, description, type, location, remote_status,
                 eligibility, required_skills, application_instructions, deadline),
            )
            new_id = cur.lastrowid
        db.commit()
        return new_id

    @staticmethod
    def find_by_id(opportunity_id):
        db = get_db()
        with db.cursor() as cur:
            cur.execute("SELECT * FROM opportunities WHERE opportunity_id = %s", (opportunity_id,))
            row = cur.fetchone()
        return Opportunity(**row) if row else None

    @staticmethod
    def list_by_employer(employer_profile_id):
        db = get_db()
        with db.cursor() as cur:
            cur.execute(
                "SELECT * FROM opportunities WHERE employer_profile_id = %s "
                "AND status <> 'archived' ORDER BY updated_at DESC",
                (employer_profile_id,),
            )
            rows = cur.fetchall()
        return [Opportunity(**r) for r in rows]