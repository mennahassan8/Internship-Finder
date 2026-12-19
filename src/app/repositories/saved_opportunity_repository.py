"""Repository for student saved-opportunity database queries."""

import pymysql

from ..db import get_db
from ..models.opportunity import OPPORTUNITY_COLUMNS, Opportunity
from ..models.saved_opportunity import DuplicateSavedOpportunityError, SavedOpportunity


class SavedOpportunityRepository:
    """Encapsulates all SQL queries for the saved_opportunities table."""

    @staticmethod
    def exists(student_profile_id, opportunity_id, *, db=None):
        conn = db or get_db()
        with conn.cursor() as cur:
            cur.execute(
                "SELECT 1 FROM saved_opportunities "
                "WHERE student_profile_id = %s AND opportunity_id = %s LIMIT 1",
                (student_profile_id, opportunity_id),
            )
            return cur.fetchone() is not None

    @staticmethod
    def find_by_id(saved_opportunity_id, *, db=None):
        conn = db or get_db()
        with conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM saved_opportunities WHERE saved_opportunity_id = %s",
                (saved_opportunity_id,),
            )
            row = cur.fetchone()
        return SavedOpportunity(**row) if row else None

    @staticmethod
    def find_by_student_and_opportunity(student_profile_id, opportunity_id, *, db=None):
        conn = db or get_db()
        with conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM saved_opportunities "
                "WHERE student_profile_id = %s AND opportunity_id = %s LIMIT 1",
                (student_profile_id, opportunity_id),
            )
            row = cur.fetchone()
        return SavedOpportunity(**row) if row else None

    @staticmethod
    def save(student_profile_id, opportunity_id, *, db=None):
        conn = db or get_db()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO saved_opportunities (student_profile_id, opportunity_id) "
                    "VALUES (%s, %s)",
                    (student_profile_id, opportunity_id),
                )
                saved_id = cur.lastrowid
            conn.commit()
            return saved_id
        except pymysql.err.IntegrityError as exc:
            conn.rollback()
            raise DuplicateSavedOpportunityError("This opportunity is already saved.") from exc
        except Exception:
            conn.rollback()
            raise

    @staticmethod
    def remove(saved_opportunity_id, student_profile_id, *, db=None):
        conn = db or get_db()
        with conn.cursor() as cur:
            cur.execute(
                "DELETE FROM saved_opportunities "
                "WHERE saved_opportunity_id = %s AND student_profile_id = %s",
                (saved_opportunity_id, student_profile_id),
            )
            affected = cur.rowcount
        conn.commit()
        return affected > 0

    @staticmethod
    def saved_opportunity_ids(student_profile_id, *, db=None):
        conn = db or get_db()
        with conn.cursor() as cur:
            cur.execute(
                "SELECT opportunity_id FROM saved_opportunities "
                "WHERE student_profile_id = %s",
                (student_profile_id,),
            )
            rows = cur.fetchall()
        return {row["opportunity_id"] for row in rows}

    @staticmethod
    def saved_map(student_profile_id, *, db=None):
        conn = db or get_db()
        with conn.cursor() as cur:
            cur.execute(
                "SELECT saved_opportunity_id, opportunity_id FROM saved_opportunities "
                "WHERE student_profile_id = %s",
                (student_profile_id,),
            )
            rows = cur.fetchall()
        return {row["opportunity_id"]: row["saved_opportunity_id"] for row in rows}

    @staticmethod
    def list_by_student(student_profile_id, *, db=None):
        conn = db or get_db()
        opp_cols = ", ".join(
            f"o.{col}" for col in OPPORTUNITY_COLUMNS if col != "opportunity_id"
        )
        with conn.cursor() as cur:
            cur.execute(
                "SELECT s.saved_opportunity_id, s.student_profile_id, s.opportunity_id, s.saved_at, "
                f"o.opportunity_id AS opp_id, {opp_cols}, ep.organization_name "
                "FROM saved_opportunities s "
                "LEFT JOIN opportunities o ON o.opportunity_id = s.opportunity_id "
                "LEFT JOIN employer_profiles ep ON ep.employer_profile_id = o.employer_profile_id "
                "WHERE s.student_profile_id = %s "
                "ORDER BY s.saved_at DESC, s.saved_opportunity_id DESC",
                (student_profile_id,),
            )
            rows = cur.fetchall()

        results = []
        for row in rows:
            opp = None
            if row.get("opp_id") is not None:
                opp_kwargs = {
                    col: row[col] for col in OPPORTUNITY_COLUMNS if col != "opportunity_id"
                }
                opp_kwargs["opportunity_id"] = row["opp_id"]
                opp = Opportunity(**opp_kwargs)

            results.append(
                SavedOpportunity.format_saved_item(
                    saved_opportunity_id=row["saved_opportunity_id"],
                    opportunity_id=row["opportunity_id"],
                    saved_at=row["saved_at"],
                    opp=opp,
                    organization_name=row.get("organization_name"),
                )
            )
        return results
