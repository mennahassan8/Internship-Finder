"""Repository for public opportunity discovery and search queries."""

from ..db import get_db
from ..models.opportunity import OPPORTUNITY_COLUMNS, Opportunity

DEFAULT_SEARCH_LIMIT = 10
MAX_SEARCH_LIMIT = 50

SORT_MAP = {
    "newest": "o.published_at DESC, o.opportunity_id DESC",
    "oldest": "o.published_at ASC, o.opportunity_id ASC",
    "deadline": "CASE WHEN o.deadline IS NULL THEN 1 ELSE 0 END, o.deadline ASC",
}


class OpportunitySearchRepository:
    """Encapsulates all SQL queries for searching and viewing public opportunities."""

    @staticmethod
    def _organization_from_row(row):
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
    def _public_select():
        cols = ", ".join(f"o.{column}" for column in OPPORTUNITY_COLUMNS)
        return (
            f"SELECT {cols}, "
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
    def _row_to_bundle(row):
        opp = Opportunity(**{column: row[column] for column in OPPORTUNITY_COLUMNS})
        return {
            "opportunity": opp,
            "organization": OpportunitySearchRepository._organization_from_row(row),
        }

    @staticmethod
    def build_search_query(q="", opp_type="", location="", skill="", deadline="",
                           sort="newest", employer="", limit=DEFAULT_SEARCH_LIMIT, page=1):
        """Build a parameterized SQL query and parameter list for opportunity search."""
        sql = (
            OpportunitySearchRepository._public_select()
            + "WHERE o.status = 'published' AND (o.deadline IS NULL OR o.deadline >= CURDATE()) "
        )
        params = []

        if q:
            if len(q) >= 3:
                sql += (
                    "AND (MATCH(o.title, o.required_skills) AGAINST (%s IN NATURAL LANGUAGE MODE) "
                    "OR o.title LIKE %s OR ep.organization_name LIKE %s) "
                )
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
            if location.lower() == "remote":
                sql += "AND o.remote_status = 'remote' "
            else:
                sql += "AND o.location LIKE %s "
                params.append(location + "%")

        if skill:
            if len(skill) >= 3:
                sql += "AND MATCH(o.title, o.required_skills) AGAINST (%s IN NATURAL LANGUAGE MODE) "
                params.append(skill)
            else:
                sql += "AND o.required_skills LIKE %s "
                params.append("%" + skill + "%")

        if deadline:
            sql += "AND o.deadline <= %s "
            params.append(deadline)

        if sort == "relevance" and q and len(q) >= 3:
            sql += (
                "ORDER BY MATCH(o.title, o.required_skills) AGAINST (%s IN NATURAL LANGUAGE MODE) DESC, "
                "o.published_at DESC "
            )
            params.append(q)
        else:
            sql += "ORDER BY " + SORT_MAP.get(sort, SORT_MAP["newest"]) + " "

        try:
            limit = max(1, min(int(limit), MAX_SEARCH_LIMIT))
        except (TypeError, ValueError):
            limit = DEFAULT_SEARCH_LIMIT
        try:
            page = max(1, int(page))
        except (TypeError, ValueError):
            page = 1

        sql += "LIMIT %s OFFSET %s"
        params.extend([limit, (page - 1) * limit])
        return sql, params

    @staticmethod
    def search(q="", opp_type="", location="", skill="", deadline="",
               sort="newest", employer="", limit=DEFAULT_SEARCH_LIMIT, page=1, *, db=None):
        """Run a filtered search for open published opportunities."""
        conn = db or get_db()
        sql, params = OpportunitySearchRepository.build_search_query(
            q, opp_type, location, skill, deadline, sort, employer, limit, page
        )
        with conn.cursor() as cur:
            cur.execute(sql, params)
            rows = cur.fetchall()
        return [OpportunitySearchRepository._row_to_bundle(row) for row in rows]

    @staticmethod
    def find_public(opportunity_id, *, db=None):
        """Fetch a single publicly viewable opportunity and its organization."""
        conn = db or get_db()
        with conn.cursor() as cur:
            cur.execute(
                OpportunitySearchRepository._public_select()
                + "WHERE o.opportunity_id = %s AND o.status NOT IN ('draft', 'archived', 'hidden')",
                (opportunity_id,),
            )
            row = cur.fetchone()
        if not row:
            return None
        return OpportunitySearchRepository._row_to_bundle(row)

    @staticmethod
    def list_published(*, db=None):
        """Fetch all open published opportunities ordered by newest first."""
        conn = db or get_db()
        with conn.cursor() as cur:
            cur.execute(
                OpportunitySearchRepository._public_select()
                + "WHERE o.status = 'published' AND (o.deadline IS NULL OR o.deadline >= CURDATE()) "
                "ORDER BY o.published_at DESC, o.opportunity_id DESC"
            )
            rows = cur.fetchall()
        return [OpportunitySearchRepository._row_to_bundle(row) for row in rows]
