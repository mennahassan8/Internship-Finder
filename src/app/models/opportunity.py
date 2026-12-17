from datetime import date

from ..db import get_db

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
TYPES = ("internship", "full_time", "part_time", "training", "other")
TYPE_LABELS = {
    "internship": "Internship",
    "full_time": "Full-time",
    "part_time": "Part-time",
    "training": "Training",
    "other": "Other",
}
REMOTE_OPTIONS = ("on_site", "remote", "hybrid")
REMOTE_LABELS = {
    "on_site": "On-site",
    "remote": "Remote",
    "hybrid": "Hybrid",
}
EDITABLE_STATUSES = ("draft", "published")

TITLE_LIMIT = 150
LOCATION_LIMIT = 120
LONG_FIELD_LIMIT = 5000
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
    def validate(data, require_publish_fields=False, require_future_deadline=False):
        
        errors = {}
        title = _text(data.get("title"))
        if not title:
            errors["title"] = "Title is required."
        elif len(title) > TITLE_LIMIT:
            errors["title"] = f"Title must be at most {TITLE_LIMIT} characters."

        location = _text(data.get("location"))
        if len(location) > LOCATION_LIMIT:
            errors["location"] = f"Location must be at most {LOCATION_LIMIT} characters."

        for field, label in (
            ("description", "Description"),
            ("required_skills", "Required skills"),
            ("eligibility", "Eligibility"),
            ("application_instructions", "Application instructions"),
        ):
            if len(_text(data.get(field))) > LONG_FIELD_LIMIT:
                errors[field] = f"{label} must be at most {LONG_FIELD_LIMIT} characters."

        job_type = _text(data.get("type"))
        if job_type and job_type not in TYPES:
            errors["type"] = "Choose a valid opportunity type."

        remote = _parse_remote(data.get("remote_status"))
        if remote and remote not in REMOTE_OPTIONS:
            errors["remote_status"] = "Choose a valid work arrangement."

        deadline_text = _text(data.get("deadline"))
        deadline = None
        if deadline_text:
            deadline = _as_date(deadline_text)
            if deadline is None:
                errors["deadline"] = "Enter a valid deadline (YYYY-MM-DD)."
            elif require_future_deadline and deadline <= date.today():
                errors["deadline"] = "Deadline must be in the future."

        if require_publish_fields:
            if not _text(data.get("description")):
                errors["description"] = "Description is required to publish."
            if not job_type:
                errors["type"] = "Opportunity type is required to publish."
            if not remote:
                errors["remote_status"] = "Work arrangement is required to publish."
            if not location and remote != "remote":
                errors["location"] = "Location is required unless the role is remote."
            if not _text(data.get("required_skills")):
                errors["required_skills"] = "Required skills are required to publish."
            if not _text(data.get("eligibility")):
                errors["eligibility"] = "Eligibility is required to publish."
            if not _text(data.get("application_instructions")):
                errors["application_instructions"] = (
                    "Application instructions are required to publish."
                )
            if not deadline_text:
                errors["deadline"] = "Deadline is required to publish."
        return errors

    def publish_errors(self):
        return Opportunity.validate(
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
        )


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

    def set_status(self, status):
        if status not in STATUSES:
            raise ValueError(f"Unknown opportunity status: {status}")
        db = get_db()
        with db.cursor() as cur:
            cur.execute(
                "UPDATE opportunities SET status = %s WHERE opportunity_id = %s",
                (status, self.opportunity_id),
            )
        db.commit()


    @staticmethod
    def _organization_from_row(row):
        return {
            "employer_profile_id": row.get("profile_employer_profile_id"),
            "organization_name": row.get("organization_name"),
            "description": row.get("organization_description"),
            "industry": row.get("organization_industry"),
            "location": row.get("organization_location"),
            "website": row.get("organization_website"),
            "organization_size": row.get("organization_size"),
            "contact_email": row.get("contact_email"),
            "contact_phone": row.get("contact_phone"),
        }

    @staticmethod
    def _public_select():
        return (
            "SELECT " + ", ".join(f"o.{column}" for column in OPPORTUNITY_COLUMNS) + ", "
            "ep.employer_profile_id AS profile_employer_profile_id, "
            "ep.organization_name, "
            "ep.description AS organization_description, "
            "ep.industry AS organization_industry, "
            "ep.location AS organization_location, "
            "ep.website AS organization_website, "
            "ep.organization_size, ep.contact_email, ep.contact_phone "
            "FROM opportunities o "
            "JOIN employer_profiles ep "
            "ON ep.employer_profile_id = o.employer_profile_id "
        )

    @staticmethod
    def list_published():
       
        db = get_db()
        with db.cursor() as cur:
            cur.execute(
                Opportunity._public_select()
                + "WHERE o.status = 'published' AND (o.deadline IS NULL OR o.deadline >= CURDATE()) "
                "ORDER BY o.published_at DESC, o.opportunity_id DESC"
            )
            rows = cur.fetchall()
        return [
            {
                "opportunity": Opportunity(**{
                    column: row[column] for column in OPPORTUNITY_COLUMNS
                }),
                "organization": Opportunity._organization_from_row(row),
            }
            for row in rows
        ]

    @staticmethod
    def find_public(opportunity_id):
        
        db = get_db()
        with db.cursor() as cur:
            cur.execute(
                Opportunity._public_select()
                + "WHERE o.opportunity_id = %s AND o.status NOT IN ('draft', 'archived', 'hidden')",
                (opportunity_id,),
            )
            row = cur.fetchone()
        if not row:
            return None
        return {
            "opportunity": Opportunity(**{
                column: row[column] for column in OPPORTUNITY_COLUMNS
            }),
            "organization": Opportunity._organization_from_row(row),
        }

    @staticmethod
    def build_search_query(q="", opp_type="", location="", skill="", deadline="",
                           sort="newest", employer="", limit=10, page=1):
        sql = Opportunity._public_select() + "WHERE o.status = 'published' AND (o.deadline IS NULL OR o.deadline >= CURDATE()) "
        params = []
        if q:
            if len(q) >= 3:
                sql += "AND (MATCH(o.title, o.required_skills) AGAINST (%s IN NATURAL LANGUAGE MODE) OR o.title LIKE %s OR ep.organization_name LIKE %s) "
                params.extend([q, q + "%", q + "%"])
            else:
                sql += "AND (o.title LIKE %s OR ep.organization_name LIKE %s) "
                params.extend([q + "%", q + "%"])
        if employer:
            sql += "AND ep.organization_name LIKE %s "
            params.append(employer + "%")
        if opp_type:
            sql += "AND o.type = %s "
            params.append(opp_type)
        if location:
            sql += "AND o.remote_status = 'remote' " if location.lower() == "remote" else "AND o.location LIKE %s "
            if location.lower() != "remote": params.append(location + "%")
        if skill:
            sql += "AND MATCH(o.title, o.required_skills) AGAINST (%s IN NATURAL LANGUAGE MODE) " if len(skill) >= 3 else "AND o.required_skills LIKE %s "
            params.append(skill if len(skill) >= 3 else "%" + skill + "%")
        if deadline:
            sql += "AND o.deadline <= %s "
            params.append(deadline)
        if sort == "relevance" and q and len(q) >= 3:
            sql += "ORDER BY MATCH(o.title, o.required_skills) AGAINST (%s IN NATURAL LANGUAGE MODE) DESC, o.published_at DESC "
            params.append(q)
        else:
            sql += "ORDER BY " + SORT_MAP.get(sort, SORT_MAP["newest"]) + " "
        try: limit = max(1, min(int(limit), 50))
        except (TypeError, ValueError): limit = 10
        try: page = max(1, int(page))
        except (TypeError, ValueError): page = 1
        sql += "LIMIT %s OFFSET %s"
        params.extend([limit, (page - 1) * limit])
        return sql, params

    @staticmethod
    def search(q="", opp_type="", location="", skill="", deadline="", sort="newest", employer="", limit=10, page=1):
        db = get_db()
        sql, params = Opportunity.build_search_query(q, opp_type, location, skill,
                                                     deadline, sort, employer, limit, page)
        with db.cursor() as cur:
            cur.execute(sql, params)
            rows = cur.fetchall()
        return [{"opportunity": Opportunity(**{c: row[c] for c in OPPORTUNITY_COLUMNS}),
                 "organization": Opportunity._organization_from_row(row)} for row in rows]
