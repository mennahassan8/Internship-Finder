from datetime import datetime

import pymysql

from ..db import get_db
from .opportunity import OPPORTUNITY_COLUMNS, REMOTE_LABELS, TYPE_LABELS, Opportunity


class DuplicateSavedOpportunityError(Exception):
    """Raised when a student attempts to save the same opportunity twice."""


def _format_dt(value):
    if not value:
        return "Recently"
    if isinstance(value, datetime):
        return value.strftime("%d %b %Y")
    return str(value)


class SavedOpportunity:
    def __init__(self, saved_opportunity_id, student_profile_id, opportunity_id,
                 saved_at=None):
        self.saved_opportunity_id = saved_opportunity_id
        self.student_profile_id = student_profile_id
        self.opportunity_id = opportunity_id
        self.saved_at = saved_at

    def saved_display(self):
        return _format_dt(self.saved_at)

    @staticmethod
    def validate_save(opportunity, student_profile_id):
        """Enforce FR-17 business rules before saving an opportunity."""
        if opportunity is None or opportunity.status in ("draft", "archived", "hidden"):
            return "This opportunity is not available to save."

        if opportunity.status == "closed":
            return "This opportunity is closed and cannot be saved."

        if not opportunity.is_open():
            return "The application deadline for this opportunity has passed, so it cannot be saved."

        if SavedOpportunity.exists(student_profile_id, opportunity.opportunity_id):
            return "This opportunity is already saved."

        return None

    @staticmethod
    def format_saved_item(saved_opportunity_id, opportunity_id, saved_at, opp,
                          organization_name=None):
        """Build a normalized view-model dictionary for a saved opportunity entry."""
        is_available = bool(opp is not None and opp.is_open())
        can_view_details = bool(
            opp is not None and opp.status not in ("draft", "archived", "hidden")
        )

        if is_available:
            availability_label = "Published"
            availability_reason = ""
        elif opp is not None and opp.status == "closed":
            availability_label = "Unavailable"
            availability_reason = "Closed by employer."
        elif opp is not None and opp.status == "published":
            availability_label = "Unavailable"
            availability_reason = "Application deadline has passed."
        else:
            availability_label = "Unavailable"
            availability_reason = "This opportunity is no longer available."

        return {
            "saved_opportunity_id": saved_opportunity_id,
            "opportunity_id": opportunity_id,
            "saved_at": saved_at,
            "saved_display": _format_dt(saved_at),
            "opportunity": opp,
            "title": opp.title if opp is not None else "Unavailable opportunity",
            "organization_name": organization_name or "Employer",
            "type_label": TYPE_LABELS.get(opp.type, opp.type or "Opportunity") if opp is not None else "Opportunity",
            "remote_label": REMOTE_LABELS.get(opp.remote_status, "") if opp is not None else "",
            "location": (opp.location or "") if opp is not None else "",
            "required_skills": (opp.required_skills or "") if opp is not None else "",
            "deadline_display": opp.deadline_display() if opp is not None else "",
            "opportunity_status": opp.status if opp is not None else "unavailable",
            "is_available": is_available,
            "can_view_details": can_view_details,
            "availability_label": availability_label,
            "availability_reason": availability_reason,
        }

    @staticmethod
    def exists(student_profile_id, opportunity_id):
        db = get_db()
        with db.cursor() as cur:
            cur.execute(
                "SELECT 1 FROM saved_opportunities "
                "WHERE student_profile_id = %s AND opportunity_id = %s LIMIT 1",
                (student_profile_id, opportunity_id),
            )
            return cur.fetchone() is not None

    @staticmethod
    def find_by_id(saved_opportunity_id):
        db = get_db()
        with db.cursor() as cur:
            cur.execute(
                "SELECT * FROM saved_opportunities WHERE saved_opportunity_id = %s",
                (saved_opportunity_id,),
            )
            row = cur.fetchone()
        return SavedOpportunity(**row) if row else None

    @staticmethod
    def find_by_student_and_opportunity(student_profile_id, opportunity_id):
        db = get_db()
        with db.cursor() as cur:
            cur.execute(
                "SELECT * FROM saved_opportunities "
                "WHERE student_profile_id = %s AND opportunity_id = %s LIMIT 1",
                (student_profile_id, opportunity_id),
            )
            row = cur.fetchone()
        return SavedOpportunity(**row) if row else None

    @staticmethod
    def save(student_profile_id, opportunity_id):
        db = get_db()
        try:
            with db.cursor() as cur:
                cur.execute(
                    "INSERT INTO saved_opportunities (student_profile_id, opportunity_id) "
                    "VALUES (%s, %s)",
                    (student_profile_id, opportunity_id),
                )
                saved_id = cur.lastrowid
            db.commit()
            return saved_id
        except pymysql.err.IntegrityError as exc:
            db.rollback()
            raise DuplicateSavedOpportunityError("This opportunity is already saved.") from exc
        except Exception:
            db.rollback()
            raise

    @staticmethod
    def remove(saved_opportunity_id, student_profile_id):
        db = get_db()
        with db.cursor() as cur:
            cur.execute(
                "DELETE FROM saved_opportunities "
                "WHERE saved_opportunity_id = %s AND student_profile_id = %s",
                (saved_opportunity_id, student_profile_id),
            )
            affected = cur.rowcount
        db.commit()
        return affected > 0

    @staticmethod
    def saved_opportunity_ids(student_profile_id):
        db = get_db()
        with db.cursor() as cur:
            cur.execute(
                "SELECT opportunity_id FROM saved_opportunities "
                "WHERE student_profile_id = %s",
                (student_profile_id,),
            )
            rows = cur.fetchall()
        return {row["opportunity_id"] for row in rows}

    @staticmethod
    def saved_map(student_profile_id):
        db = get_db()
        with db.cursor() as cur:
            cur.execute(
                "SELECT saved_opportunity_id, opportunity_id FROM saved_opportunities "
                "WHERE student_profile_id = %s",
                (student_profile_id,),
            )
            rows = cur.fetchall()
        return {row["opportunity_id"]: row["saved_opportunity_id"] for row in rows}

    @staticmethod
    def list_by_student(student_profile_id):
        db = get_db()
        with db.cursor() as cur:
            cur.execute(
                "SELECT s.saved_opportunity_id, s.student_profile_id, s.opportunity_id, s.saved_at, "
                "o.opportunity_id AS opp_id, "
                + ", ".join(f"o.{col}" for col in OPPORTUNITY_COLUMNS if col != "opportunity_id")
                + ", ep.organization_name "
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
