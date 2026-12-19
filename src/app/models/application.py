from datetime import datetime

from .application_status_history import STATUS_LABELS

STATUSES = (
    "submitted", "under_review", "shortlisted", "accepted", "rejected", "withdrawn",
)
ACTIVE_STATUSES = ("submitted", "under_review", "shortlisted", "accepted")
WITHDRAWABLE_STATUSES = ("submitted", "under_review", "shortlisted")
ALLOWED_TRANSITIONS = {
    "submitted": ("under_review",),
    "under_review": ("shortlisted", "rejected"),
    "shortlisted": ("accepted", "rejected"),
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
    def validate_submission(opportunity, student_profile, active_cv,
                            cover_message, confirm_eligibility, full_name,
                            already_applied=False):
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

        if already_applied:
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

    # TODO(bonus): remove these zero-SQL compatibility shims after legacy callers
    # and tests have migrated to ApplicationRepository.
    @staticmethod
    def change_status(application_id, new_status, changed_by, change_note=None):
        from ..repositories.application_repository import ApplicationRepository

        return ApplicationRepository().change_status(
            application_id, new_status, changed_by, change_note
        )

    @staticmethod
    def exists(student_profile_id, opportunity_id):
        from ..repositories.application_repository import ApplicationRepository

        return ApplicationRepository().exists(student_profile_id, opportunity_id)

    @staticmethod
    def find_by_student_and_opportunity(student_profile_id, opportunity_id):
        from ..repositories.application_repository import ApplicationRepository

        return ApplicationRepository().find_by_student_and_opportunity(
            student_profile_id, opportunity_id
        )

    @staticmethod
    def find_by_id(application_id):
        from ..repositories.application_repository import ApplicationRepository

        return ApplicationRepository().get_by_id(application_id)

    @staticmethod
    def create(student_profile_id, opportunity_id, cv_id, cover_message, user_id):
        from ..repositories.application_repository import ApplicationRepository

        return ApplicationRepository().create(
            student_profile_id, opportunity_id, cv_id, cover_message, user_id
        )

    @staticmethod
    def applied_opportunity_ids(student_profile_id):
        from ..repositories.application_repository import ApplicationRepository

        return ApplicationRepository().applied_opportunity_ids(student_profile_id)

    @staticmethod
    def list_by_student(student_profile_id):
        from ..repositories.application_repository import ApplicationRepository

        return ApplicationRepository().list_by_student(student_profile_id)

    @staticmethod
    def find_detail_for_student(application_id, student_profile_id):
        from ..repositories.application_repository import ApplicationRepository

        return ApplicationRepository().find_detail_for_student(
            application_id, student_profile_id
        )

    @staticmethod
    def recent_for_dashboard(student_profile_id, limit=5):
        from ..repositories.application_repository import ApplicationRepository

        return ApplicationRepository().recent_for_dashboard(student_profile_id, limit)

    @staticmethod
    def withdraw(application_id, student_profile_id, user_id):
        from ..repositories.application_repository import ApplicationRepository

        return ApplicationRepository().withdraw(
            application_id, student_profile_id, user_id
        )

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
        from ..repositories.application_repository import ApplicationRepository

        return ApplicationRepository().list_by_opportunity(
            opportunity_id, status, sort
        )

    @staticmethod
    def find_detail_for_employer(application_id, employer_profile_id):
        from ..repositories.application_repository import ApplicationRepository

        return ApplicationRepository().find_detail_for_employer(
            application_id, employer_profile_id
        )
