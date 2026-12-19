"""Storage for opportunity listings, including public/search views."""

from __future__ import annotations

from typing import Any

from ..models.application import STATUSES as APPLICATION_STATUSES
from ..models.opportunity import OPPORTUNITY_COLUMNS, STATUSES, Opportunity
from .base_repository import BaseRepository
from .opportunity_search_repository import SORT_MAP, OpportunitySearchRepository


class OpportunityRepository(BaseRepository):
    """All SQL for opportunities. Controllers receive domain models/bundles."""

    @staticmethod
    def _public_select() -> str:
        """Base SELECT for views that show a listing with its organization."""
        return OpportunitySearchRepository._public_select()

    @staticmethod
    def _organization_from_row(row: dict[str, Any]) -> dict[str, Any]:
        return OpportunitySearchRepository._organization_from_row(row)

    @staticmethod
    def _bundle(row: dict[str, Any]) -> dict[str, Any]:
        return OpportunitySearchRepository._row_to_bundle(row)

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
        return OpportunitySearchRepository.build_search_query(
            q, opp_type, location, skill, deadline, sort, employer, limit, page
        )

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
