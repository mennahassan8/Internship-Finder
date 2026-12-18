from datetime import date

from ..db import get_db
from ..utils.constants import OPP_DESC_MAX, OPP_LOCATION_MAX
from ..utils.validators import (
    OPPORTUNITY_TYPES, REMOTE_OPTIONS, TITLE_MAX,
    validate_opportunity as _validate_opportunity,
)

STATUSES = ("draft", "published", "closed", "archived", "hidden")
STATUS_LABELS = {
    "draft": "Draft",
    "published": "Published",
    "closed": "Closed",
    "archived": "Archived",
    "hidden": "Hidden",
}
STATUS_BADGES = {
    "draft": "badge-submitted",
    "published": "badge-accepted",
    "closed": "badge-rejected",
    "archived": "badge-neutral",
    "hidden": "badge-neutral",
}
TYPES = OPPORTUNITY_TYPES
TYPE_LABELS = {
    "internship": "Internship",
    "full_time": "Full-time",
    "part_time": "Part-time",
    "training": "Training",
    "other": "Other",
}
REMOTE_OPTIONS = REMOTE_OPTIONS
REMOTE_LABELS = {
    "on_site": "On-site",
    "remote": "Remote",
    "hybrid": "Hybrid",
}
EDITABLE_STATUSES = ("draft", "published")

TITLE_LIMIT = TITLE_MAX
LOCATION_LIMIT = OPP_LOCATION_MAX
LONG_FIELD_LIMIT = OPP_DESC_MAX
DEFAULT_SEARCH_LIMIT = 10
MAX_SEARCH_LIMIT = 50

OPPORTUNITY_COLUMNS = (
    "opportunity_id", "employer_profile_id", "title", "description", "type",
    "location", "remote_status", "eligibility", "required_skills",
    "application_instructions", "deadline", "status", "published_at",
    "created_at", "updated_at",
)

SORT_MAP = {
    "newest": "o.published_at DESC, o.opportunity_id DESC",
    "oldest": "o.published_at ASC, o.opportunity_id ASC",
    "deadline": "CASE WHEN o.deadline IS NULL THEN 1 ELSE 0 END, o.deadline ASC",
}


def _text(value):
    if value is None:
        return ""
    if isinstance(value, str):
        return value.strip()
    return str(value).strip()


def _as_date(value):
    if not value:
        return None
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value))
    except (TypeError, ValueError):
        return None


def _parse_remote(value):
    value = _text(value)
    return value or None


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

    def status_label(self):
        return STATUS_LABELS.get(self.status, (self.status or "draft").title())

    def status_badge_class(self):
        return STATUS_BADGES.get(self.status, "badge-neutral")

    def type_label(self):
        return TYPE_LABELS.get(self.type, self.type or "Not set")

    def remote_label(self):
        return REMOTE_LABELS.get(self.remote_status, "Not set")

    def is_editable(self):
        return self.status in EDITABLE_STATUSES

    def is_open(self):
        due = _as_date(self.deadline)
        return self.status == "published" and due is not None and due >= date.today()

    def deadline_display(self):
        due = _as_date(self.deadline)
        return due.strftime("%d %b %Y") if due else "No deadline"

    def published_display(self):
        if not self.published_at:
            return ""
        return self.published_at.strftime("%d %b %Y")

    @staticmethod
    def clean(data, require_publish_fields=False, require_future_deadline=False,
              *, legacy=None):
        cleaned, errors = _validate_opportunity(
            data,
            require_publish_fields=require_publish_fields,
            require_future_deadline=require_future_deadline,
            legacy=legacy,
        )
        # normalize empties to None for DB
        for key in ("description", "type", "location", "remote_status", "eligibility",
                    "required_skills", "application_instructions", "deadline"):
            if cleaned.get(key) == "":
                cleaned[key] = None
        return cleaned, errors

    @staticmethod
    def validate(data, require_publish_fields=False, require_future_deadline=False,
                 *, legacy=None):
        _, errors = Opportunity.clean(
            data,
            require_publish_fields=require_publish_fields,
            require_future_deadline=require_future_deadline,
            legacy=legacy,
        )
        return errors

    def publish_errors(self):
        _, errors = Opportunity.clean(
            {
                "title": self.title,
                "description": self.description,
                "type": self.type,
                "location": self.location,
                "remote_status": self.remote_status,
                "required_skills": self.required_skills,
                "eligibility": self.eligibility,
                "application_instructions": self.application_instructions,
                "deadline": self.deadline,
            },
            require_publish_fields=True,
            require_future_deadline=True,
            legacy={"eligibility": self.eligibility or ""},
        )
        return errors
    @staticmethod
    def create_draft(employer_profile_id, title, description=None, type=None,
                     location=None, remote_status=None, eligibility=None,
                     required_skills=None, application_instructions=None,
                     deadline=None):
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

    @staticmethod
    def list_archived_by_employer(employer_profile_id):
        db = get_db()
        with db.cursor() as cur:
            cur.execute(
                "SELECT * FROM opportunities WHERE employer_profile_id = %s "
                "AND status = 'archived' ORDER BY updated_at DESC",
                (employer_profile_id,),
            )
            rows = cur.fetchall()
        return [Opportunity(**r) for r in rows]

    def update(self, title, description=None, type=None, location=None,
               remote_status=None, eligibility=None, required_skills=None,
               application_instructions=None, deadline=None):
        db = get_db()
        with db.cursor() as cur:
            cur.execute(
                "UPDATE opportunities SET title = %s, description = %s, type = %s, "
                "location = %s, remote_status = %s, eligibility = %s, "
                "required_skills = %s, application_instructions = %s, deadline = %s "
                "WHERE opportunity_id = %s",
                (title, description, type, location, remote_status, eligibility,
                 required_skills, application_instructions, deadline,
                 self.opportunity_id),
            )
        db.commit()

    def publish(self):
        db = get_db()
        with db.cursor() as cur:
            cur.execute(
                "UPDATE opportunities SET status = 'published', published_at = NOW() "
                "WHERE opportunity_id = %s",
                (self.opportunity_id,),
            )
        db.commit()

    def set_status(self, status, *, db=None, commit=True):
        if status not in STATUSES:
            raise ValueError(f"Unknown opportunity status: {status}")
        conn = db or get_db()
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE opportunities SET status = %s WHERE opportunity_id = %s",
                (status, self.opportunity_id),
            )
        if commit:
            conn.commit()

    @staticmethod
    def list_published():
        from ..repositories.opportunity_search_repository import OpportunitySearchRepository

        return OpportunitySearchRepository.list_published(db=get_db())

    @staticmethod
    def find_public(opportunity_id):
        from ..repositories.opportunity_search_repository import OpportunitySearchRepository

        return OpportunitySearchRepository.find_public(opportunity_id, db=get_db())

    @staticmethod
    def build_search_query(q="", opp_type="", location="", skill="", deadline="",
                           sort="newest", employer="", limit=DEFAULT_SEARCH_LIMIT, page=1):
        from ..repositories.opportunity_search_repository import OpportunitySearchRepository

        return OpportunitySearchRepository.build_search_query(
            q, opp_type, location, skill, deadline, sort, employer, limit, page
        )

    @staticmethod
    def search(q="", opp_type="", location="", skill="", deadline="", sort="newest",
               employer="", limit=DEFAULT_SEARCH_LIMIT, page=1):
        from ..repositories.opportunity_search_repository import OpportunitySearchRepository

        return OpportunitySearchRepository.search(
            q, opp_type, location, skill, deadline, sort, employer, limit, page,
            db=get_db(),
        )
