"""Storage for opportunity listings, including public/search views."""

from __future__ import annotations

from typing import Any

from ..models.application import STATUSES as APPLICATION_STATUSES
from ..models.opportunity import OPPORTUNITY_COLUMNS, STATUSES, Opportunity
from .base_repository import BaseRepository

# Sort fragments are SQL, so they live here rather than in the model.
SORT_MAP = {
    "newest": "o.published_at DESC, o.opportunity_id DESC",
    "oldest": "o.published_at ASC, o.opportunity_id ASC",
    "deadline": "CASE WHEN o.deadline IS NULL THEN 1 ELSE 0 END, o.deadline ASC",
}


class OpportunityRepository(BaseRepository):
    """All SQL for opportunities. Controllers receive domain models/bundles."""

    @staticmethod
    def _public_select() -> str:
        """Base SELECT for views that show a listing with its organization."""
        return (
            "SELECT " + ", ".join(f"o.{column}" for column in OPPORTUNITY_COLUMNS) + ", "
            "ep.employer_profile_id AS profile_employer_profile_id, "
            "ep.user_id AS organization_user_id, "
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
    def _organization_from_row(row: dict[str, Any]) -> dict[str, Any]:
        return {
            "employer_profile_id": row.get("profile_employer_profile_id"),
            "user_id": row.get("organization_user_id"),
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
    def _bundle(row: dict[str, Any]) -> dict[str, Any]:
        return {
            "opportunity": Opportunity(**{
                column: row[column] for column in OPPORTUNITY_COLUMNS
            }),
            "organization": OpportunityRepository._organization_from_row(row),
        }

    def get_by_id(self, opportunity_id: int) -> Opportunity | None:
        row = self._fetch_one(
            "SELECT * FROM opportunities WHERE opportunity_id = %s", (opportunity_id,)
        )
        return self._build(Opportunity, row)

    def create_draft(
        self,
        employer_profile_id: int,
        title: str,
        description: str | None = None,
        type: str | None = None,
        location: str | None = None,
        remote_status: str | None = None,
        eligibility: str | None = None,
        required_skills: str | None = None,
        application_instructions: str | None = None,
        deadline: Any = None,
        *,
        commit: bool = True,
    ) -> int:
        result = self._execute(
            "INSERT INTO opportunities (employer_profile_id, title, description, type, "
            "location, remote_status, eligibility, required_skills, "
            "application_instructions, deadline, status) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'draft')",
            (employer_profile_id, title, description, type, location, remote_status,
             eligibility, required_skills, application_instructions, deadline),
            commit=commit,
        )
        return int(result.lastrowid)

    def list_by_employer(self, employer_profile_id: int) -> list[Opportunity]:
        rows = self._fetch_all(
            "SELECT * FROM opportunities WHERE employer_profile_id = %s "
            "AND status <> 'archived' ORDER BY updated_at DESC",
            (employer_profile_id,),
        )
        return self._build_many(Opportunity, rows)

    def list_archived_by_employer(self, employer_profile_id: int) -> list[Opportunity]:
        rows = self._fetch_all(
            "SELECT * FROM opportunities WHERE employer_profile_id = %s "
            "AND status = 'archived' ORDER BY updated_at DESC",
            (employer_profile_id,),
        )
        return self._build_many(Opportunity, rows)

    def update(
        self,
        listing: Opportunity,
        title: str,
        description: str | None = None,
        type: str | None = None,
        location: str | None = None,
        remote_status: str | None = None,
        eligibility: str | None = None,
        required_skills: str | None = None,
        application_instructions: str | None = None,
        deadline: Any = None,
        *,
        commit: bool = True,
    ) -> None:
        self._execute(
            "UPDATE opportunities SET title = %s, description = %s, type = %s, "
            "location = %s, remote_status = %s, eligibility = %s, "
            "required_skills = %s, application_instructions = %s, deadline = %s "
            "WHERE opportunity_id = %s",
            (title, description, type, location, remote_status, eligibility,
             required_skills, application_instructions, deadline,
             listing.opportunity_id),
            commit=commit,
        )

    def publish(self, listing: Opportunity, *, commit: bool = True) -> None:
        self._execute(
            "UPDATE opportunities SET status = 'published', published_at = NOW() "
            "WHERE opportunity_id = %s",
            (listing.opportunity_id,),
            commit=commit,
        )

    def set_status(
        self, listing: Opportunity, status: str, *, commit: bool = True
    ) -> None:
        if status not in STATUSES:
            raise ValueError(f"Unknown opportunity status: {status}")
        self._execute(
            "UPDATE opportunities SET status = %s WHERE opportunity_id = %s",
            (status, listing.opportunity_id),
            commit=commit,
        )

    def list_published(self) -> list[dict[str, Any]]:
        rows = self._fetch_all(
            self._public_select()
            + "WHERE o.status = 'published' AND (o.deadline IS NULL OR o.deadline >= CURDATE()) "
            "ORDER BY o.published_at DESC, o.opportunity_id DESC"
        )
        return [self._bundle(row) for row in rows]

    def find_public(self, opportunity_id: int) -> dict[str, Any] | None:
        row = self._fetch_one(
            self._public_select()
            + "WHERE o.opportunity_id = %s AND o.status NOT IN ('draft', 'archived', 'hidden')",
            (opportunity_id,),
        )
        return self._bundle(row) if row is not None else None

    @staticmethod
    def build_search_query(
        q: str = "", opp_type: str = "", location: str = "", skill: str = "",
        deadline: str = "", sort: str = "newest", employer: str = "",
        limit: int = 10, page: int = 1,
    ) -> tuple[str, list[Any]]:
        """Build the public search SQL; all user values stay in ``params``."""
        sql = (
            OpportunityRepository._public_select()
            + "WHERE o.status = 'published' AND (o.deadline IS NULL OR o.deadline >= CURDATE()) "
        )
        params: list[Any] = []
        if q:
            if len(q) >= 3:
                sql += ("AND (MATCH(o.title, o.required_skills) AGAINST (%s IN NATURAL LANGUAGE MODE) "
                        "OR o.title LIKE %s OR ep.organization_name LIKE %s) ")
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
            sql += ("AND o.remote_status = 'remote' " if location.lower() == "remote"
                    else "AND o.location LIKE %s ")
            if location.lower() != "remote":
                params.append(location + "%")
        if skill:
            sql += ("AND MATCH(o.title, o.required_skills) AGAINST (%s IN NATURAL LANGUAGE MODE) "
                    if len(skill) >= 3 else "AND o.required_skills LIKE %s ")
            params.append(skill if len(skill) >= 3 else "%" + skill + "%")
        if deadline:
            sql += "AND o.deadline <= %s "
            params.append(deadline)
        if sort == "relevance" and q and len(q) >= 3:
            sql += ("ORDER BY MATCH(o.title, o.required_skills) "
                    "AGAINST (%s IN NATURAL LANGUAGE MODE) DESC, o.published_at DESC ")
            params.append(q)
        else:
            sql += "ORDER BY " + SORT_MAP.get(sort, SORT_MAP["newest"]) + " "
        try:
            limit = max(1, min(int(limit), 50))
        except (TypeError, ValueError):
            limit = 10
        try:
            page = max(1, int(page))
        except (TypeError, ValueError):
            page = 1
        sql += "LIMIT %s OFFSET %s"
        params.extend([limit, (page - 1) * limit])
        return sql, params

    def search(
        self, q: str = "", opp_type: str = "", location: str = "", skill: str = "",
        deadline: str = "", sort: str = "newest", employer: str = "",
        limit: int = 10, page: int = 1,
    ) -> list[dict[str, Any]]:
        sql, params = self.build_search_query(
            q, opp_type, location, skill, deadline, sort, employer, limit, page
        )
        rows = self._fetch_all(sql, params)
        return [self._bundle(row) for row in rows]

    def count_applications_per_listing(
        self, employer_profile_id: int
    ) -> list[dict[str, Any]]:
        """Return every listing for this employer with its application total.

        LEFT JOIN + COUNT(a.application_id) means listings with no applications
        are still returned with application_count 0. The WHERE clause scopes the
        result to one employer so no other employer's data can leak.
        """
        rows = self._fetch_all(
            "SELECT o.opportunity_id, o.title, "
            "COUNT(a.application_id) AS application_count "
            "FROM opportunities o "
            "LEFT JOIN applications a ON a.opportunity_id = o.opportunity_id "
            "WHERE o.employer_profile_id = %s "
            "GROUP BY o.opportunity_id, o.title "
            "ORDER BY o.updated_at DESC, o.opportunity_id DESC",
            (employer_profile_id,),
        )
        return [
            {
                "opportunity_id": row["opportunity_id"],
                "title": row["title"],
                "application_count": int(row.get("application_count") or 0),
            }
            for row in rows
        ]

    def count_applications_by_status(
        self, employer_profile_id: int
    ) -> dict[str, int]:
        """Count applications by status for one employer, zero-filling all statuses.

        Uses the real statuses from the Application model so the dashboard always
        shows the full set (with 0 when there are none). Rows with a NULL status
        come from listings that have no applications and are ignored.
        """
        rows = self._fetch_all(
            "SELECT a.current_status AS status, "
            "COUNT(a.application_id) AS application_count "
            "FROM opportunities o "
            "LEFT JOIN applications a ON a.opportunity_id = o.opportunity_id "
            "WHERE o.employer_profile_id = %s "
            "GROUP BY a.current_status",
            (employer_profile_id,),
        )
        counts: dict[str, int] = {status: 0 for status in APPLICATION_STATUSES}
        for row in rows:
            status = row.get("status")
            # NULL status means "no application row" (LEFT JOIN); skip it.
            if status in counts:
                counts[status] = int(row.get("application_count") or 0)
        return counts
