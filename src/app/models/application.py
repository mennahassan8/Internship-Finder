from datetime import datetime

import pymysql

from ..db import get_db
from .application_status_history import STATUS_LABELS, ApplicationStatusHistory
from .cv import CV
from .opportunity import Opportunity, REMOTE_LABELS, TYPE_LABELS
from .student_profile import StudentProfile

STATUSES = ("submitted", "under_review", "shortlisted", "accepted", "rejected", "withdrawn")
ACTIVE_STATUSES = ("submitted", "under_review", "shortlisted", "accepted")
WITHDRAWABLE_STATUSES = ("submitted", "under_review", "shortlisted")
ALLOWED_TRANSITIONS = {
    "submitted": ("under_review", "withdrawn"),
    "under_review": ("shortlisted", "rejected", "withdrawn"),
    "shortlisted": ("accepted", "rejected", "withdrawn"),
    "accepted": (),
    "rejected": (),
    "withdrawn": (),
}
COVER_MESSAGE_LIMIT = 2000
APPLICANT_SORT_MAP = {
    "newest": "a.submitted_at DESC, a.application_id DESC",
    "oldest": "a.submitted_at ASC, a.application_id ASC",
}


class DuplicateApplicationError(Exception):
    """Raised when a student already has an application for an opportunity."""


class ApplicationWithdrawalError(ValueError):
    """Raised when an application cannot be withdrawn in its current state."""


def _format_dt(value):
    if not value:
        return "Recently"
    if isinstance(value, datetime):
        return value.strftime("%d %b %Y")
    return str(value)


class Application:
    def __init__(self, application_id, student_profile_id, opportunity_id,
                 cv_id=None, cover_message=None, current_status="submitted",
                 submitted_at=None):
        self.application_id = application_id
        self.student_profile_id = student_profile_id
        self.opportunity_id = opportunity_id
        self.cv_id = cv_id
        self.cover_message = cover_message
        self.current_status = current_status
        self.submitted_at = submitted_at

    def status_label(self):
        return STATUS_LABELS.get(
            self.current_status,
            (self.current_status or "submitted").replace("_", " ").title(),
        )

    def status_badge_class(self):
        return f"badge-{self.current_status or 'submitted'}"

    def submitted_display(self):
        return _format_dt(self.submitted_at)

    @staticmethod
    def is_transition_allowed(old_status, new_status):
        return new_status in ALLOWED_TRANSITIONS.get(old_status, ())

    @staticmethod
    def is_withdrawable(status):
        return status in WITHDRAWABLE_STATUSES

    @staticmethod
    def change_status(application_id, new_status, changed_by, change_note=None):
        """Atomically transition application status and append a history row."""
        app = Application.find_by_id(application_id)
        if app is None:
            raise ValueError("Application not found.")
        old_status = app.current_status
        if not Application.is_transition_allowed(old_status, new_status):
            raise ValueError("Invalid application status transition.")

        db = get_db()
        try:
            with db.cursor() as cur:
                cur.execute(
                    "UPDATE applications SET current_status = %s WHERE application_id = %s",
                    (new_status, application_id),
                )
                ApplicationStatusHistory.add(
                    application_id=application_id,
                    old_status=old_status,
                    new_status=new_status,
                    changed_by=changed_by,
                    change_note=change_note or None,
                    commit=False,
                )
            db.commit()
            return old_status, new_status
        except Exception:
            db.rollback()
            raise

    @staticmethod
    def validate_submission(opportunity, student_profile, active_cv,
                            cover_message, confirm_eligibility, full_name):
        """Enforce FR-19 business rules before creating an application."""
        errors = {}

        if opportunity is None or opportunity.status in ("draft", "archived", "hidden"):
            errors["listing"] = "This opportunity is not available for applications."
            return errors

        if not opportunity.is_open():
            if opportunity.status == "closed":
                errors["listing"] = "This opportunity is closed and no longer accepting applications."
            else:
                errors["listing"] = "The application deadline for this opportunity has passed."
            return errors

        if Application.exists(student_profile.student_profile_id, opportunity.opportunity_id):
            errors["duplicate"] = "You have already applied to this opportunity."
            return errors

        if active_cv is None:
            errors["cv"] = "You must upload an active CV before applying."

        missing_profile = (
            not (full_name or "").strip()
            or not (student_profile.university or "").strip()
            or not (student_profile.program or "").strip()
            or not student_profile.graduation_year
        )
        if missing_profile:
            errors["profile"] = (
                "Complete your student profile (full name, university, program, "
                "and graduation year) before applying."
            )

        if not confirm_eligibility:
            errors["confirm_eligibility"] = (
                "Please confirm that you meet the eligibility requirements and "
                "that your application details are accurate."
            )

        if cover_message and len(cover_message) > COVER_MESSAGE_LIMIT:
            errors["cover_message"] = (
                f"Cover message must be at most {COVER_MESSAGE_LIMIT} characters."
            )

        return errors

    @staticmethod
    def exists(student_profile_id, opportunity_id):
        db = get_db()
        with db.cursor() as cur:
            cur.execute(
                "SELECT 1 FROM applications "
                "WHERE student_profile_id = %s AND opportunity_id = %s LIMIT 1",
                (student_profile_id, opportunity_id),
            )
            return cur.fetchone() is not None

    @staticmethod
    def find_by_student_and_opportunity(student_profile_id, opportunity_id):
        db = get_db()
        with db.cursor() as cur:
            cur.execute(
                "SELECT * FROM applications "
                "WHERE student_profile_id = %s AND opportunity_id = %s LIMIT 1",
                (student_profile_id, opportunity_id),
            )
            row = cur.fetchone()
        return Application(**row) if row else None

    @staticmethod
    def find_by_id(application_id):
        db = get_db()
        with db.cursor() as cur:
            cur.execute(
                "SELECT * FROM applications WHERE application_id = %s",
                (application_id,),
            )
            row = cur.fetchone()
        return Application(**row) if row else None

    @staticmethod
    def create(student_profile_id, opportunity_id, cv_id, cover_message, user_id):
        """Atomically create application + initial 'submitted' history row."""
        db = get_db()
        try:
            with db.cursor() as cur:
                cur.execute(
                    "INSERT INTO applications "
                    "(student_profile_id, opportunity_id, cv_id, cover_message, current_status) "
                    "VALUES (%s, %s, %s, %s, 'submitted')",
                    (student_profile_id, opportunity_id, cv_id, cover_message or None),
                )
                application_id = cur.lastrowid
                ApplicationStatusHistory.add(
                    application_id=application_id,
                    old_status="",
                    new_status="submitted",
                    changed_by=user_id,
                    change_note="Application submitted",
                    commit=False,
                )
            db.commit()
            return application_id
        except pymysql.err.IntegrityError as exc:
            db.rollback()
            raise DuplicateApplicationError(
                "You have already applied to this opportunity."
            ) from exc
        except Exception:
            db.rollback()
            raise

    @staticmethod
    def applied_opportunity_ids(student_profile_id):
        db = get_db()
        with db.cursor() as cur:
            cur.execute(
                "SELECT opportunity_id FROM applications WHERE student_profile_id = %s",
                (student_profile_id,),
            )
            rows = cur.fetchall()
        return {row["opportunity_id"] for row in rows}

    @staticmethod
    def list_by_student(student_profile_id):
        db = get_db()
        with db.cursor() as cur:
            cur.execute(
                "SELECT a.application_id, a.student_profile_id, a.opportunity_id, "
                "a.cv_id, a.cover_message, a.current_status, a.submitted_at, "
                "o.title AS opportunity_title, o.type AS opportunity_type, "
                "o.location AS opportunity_location, o.remote_status, "
                "o.deadline, o.status AS opportunity_status, "
                "ep.organization_name, "
                "c.file_name AS cv_file_name, "
                "(SELECT MAX(h.changed_at) FROM application_status_history h "
                " WHERE h.application_id = a.application_id) AS last_updated_at "
                "FROM applications a "
                "JOIN opportunities o ON o.opportunity_id = a.opportunity_id "
                "JOIN employer_profiles ep ON ep.employer_profile_id = o.employer_profile_id "
                "LEFT JOIN cvs c ON c.cv_id = a.cv_id "
                "WHERE a.student_profile_id = %s "
                "ORDER BY a.submitted_at DESC, a.application_id DESC",
                (student_profile_id,),
            )
            rows = cur.fetchall()

        results = []
        for row in rows:
            status = row["current_status"]
            updated_at = row.get("last_updated_at") or row["submitted_at"]
            results.append({
                "application_id": row["application_id"],
                "opportunity_id": row["opportunity_id"],
                "title": row["opportunity_title"],
                "organization_name": row["organization_name"],
                "type_label": TYPE_LABELS.get(row["opportunity_type"], row["opportunity_type"] or "Opportunity"),
                "remote_label": REMOTE_LABELS.get(row["remote_status"], ""),
                "location": row["opportunity_location"] or "",
                "opportunity_status": row["opportunity_status"],
                "current_status": status,
                "status": status,
                "status_label": STATUS_LABELS.get(status, status.replace("_", " ").title()),
                "status_badge_class": f"badge-{status}",
                "submitted_at": row["submitted_at"],
                "submitted_display": _format_dt(row["submitted_at"]),
                "updated": _format_dt(updated_at),
                "cv_id": row["cv_id"],
                "cv_file_name": row["cv_file_name"],
                "cover_message": row["cover_message"],
            })
        return results

    @staticmethod
    def _safe_interviews(application_id):
        """Return Interview objects when the interviews table exists, else []."""
        from .interview import Interview
        try:
            return Interview.list_by_application(application_id)
        except pymysql.err.ProgrammingError:
            return []

    @staticmethod
    def find_detail_for_student(application_id, student_profile_id):
        db = get_db()
        with db.cursor() as cur:
            cur.execute(
                "SELECT * FROM applications "
                "WHERE application_id = %s AND student_profile_id = %s LIMIT 1",
                (application_id, student_profile_id),
            )
            app_row = cur.fetchone()
        if not app_row:
            return None

        application = Application(**app_row)
        opp_bundle = Opportunity.find_public(application.opportunity_id)
        if opp_bundle is None:
            opp = Opportunity.find_by_id(application.opportunity_id)
            organization = None
            if opp is not None:
                with db.cursor() as cur:
                    cur.execute(
                        "SELECT employer_profile_id, organization_name, industry, "
                        "location, website, contact_email "
                        "FROM employer_profiles WHERE employer_profile_id = %s",
                        (opp.employer_profile_id,),
                    )
                    organization = cur.fetchone()
        else:
            opp = opp_bundle["opportunity"]
            organization = opp_bundle["organization"]

        cv = CV.find_by_id(application.cv_id) if application.cv_id else None
        history = ApplicationStatusHistory.list_by_application(application.application_id)
        interviews = Application._safe_interviews(application.application_id)
        return {
            "application": application,
            "opportunity": opp,
            "organization": organization or {},
            "cv": cv,
            "history": history,
            "interviews": interviews,
        }

    @staticmethod
    def recent_for_dashboard(student_profile_id, limit=5):
        items = Application.list_by_student(student_profile_id)
        active_count = sum(1 for item in items if item["current_status"] in ACTIVE_STATUSES)
        return active_count, items[:limit]

    @staticmethod
    def format_applicant_summary(row):
        status = row["current_status"]
        return {
            "application_id": row["application_id"],
            "opportunity_id": row["opportunity_id"],
            "student_profile_id": row["student_profile_id"],
            "student_name": row.get("student_name") or "Student",
            "university": row.get("university") or "",
            "program": row.get("program") or "",
            "graduation_year": row.get("graduation_year"),
            "current_status": status,
            "status_label": STATUS_LABELS.get(status, status.replace("_", " ").title()),
            "status_badge_class": f"badge-{status}",
            "submitted_at": row.get("submitted_at"),
            "submitted_display": _format_dt(row.get("submitted_at")),
            "cv_id": row.get("cv_id"),
            "cv_file_name": row.get("cv_file_name"),
            "has_cv": bool(row.get("cv_id") and row.get("cv_file_name")),
        }

    @staticmethod
    def list_by_opportunity(opportunity_id, status="", sort="newest"):
        db = get_db()
        sql = (
            "SELECT a.application_id, a.student_profile_id, a.opportunity_id, "
            "a.cv_id, a.current_status, a.submitted_at, u.full_name AS student_name, "
            "sp.university, sp.program, sp.graduation_year, c.file_name AS cv_file_name "
            "FROM applications a JOIN student_profiles sp "
            "ON sp.student_profile_id = a.student_profile_id "
            "JOIN users u ON u.user_id = sp.user_id "
            "LEFT JOIN cvs c ON c.cv_id = a.cv_id "
            "WHERE a.opportunity_id = %s "
        )
        params = [opportunity_id]
        if status in STATUSES:
            sql += "AND a.current_status = %s "
            params.append(status)
        sql += "ORDER BY " + APPLICANT_SORT_MAP.get(sort, APPLICANT_SORT_MAP["newest"])
        with db.cursor() as cur:
            cur.execute(sql, params)
            rows = cur.fetchall()
        return [Application.format_applicant_summary(row) for row in rows]

    @staticmethod
    def find_detail_for_employer(application_id, employer_profile_id):
        db = get_db()
        with db.cursor() as cur:
            cur.execute(
                "SELECT a.* FROM applications a JOIN opportunities o "
                "ON o.opportunity_id = a.opportunity_id "
                "WHERE a.application_id = %s AND o.employer_profile_id = %s LIMIT 1",
                (application_id, employer_profile_id),
            )
            app_row = cur.fetchone()
        if not app_row:
            return None
        application = Application(**app_row)
        opportunity = Opportunity.find_by_id(application.opportunity_id)
        with db.cursor() as cur:
            cur.execute("SELECT * FROM student_profiles WHERE student_profile_id = %s LIMIT 1",
                        (application.student_profile_id,))
            sp_row = cur.fetchone()
        student_profile = StudentProfile(**sp_row) if sp_row else None
        student_name = "Student"
        if student_profile:
            with db.cursor() as cur:
                cur.execute("SELECT full_name FROM users WHERE user_id = %s LIMIT 1",
                            (student_profile.user_id,))
                user_row = cur.fetchone()
            if user_row:
                student_name = user_row.get("full_name") or student_name
        cv = CV.find_by_id(application.cv_id) if application.cv_id else None
        return {
            "application": application,
            "opportunity": opportunity,
            "student_name": student_name,
            "student_user_id": student_profile.user_id if student_profile else None,
            "student_profile": student_profile,
            "cv": cv,
            "history": ApplicationStatusHistory.list_by_application(application.application_id),
            "interviews": Application._safe_interviews(application.application_id),
        }
