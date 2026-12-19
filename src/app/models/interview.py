from datetime import datetime

MODES = ("online", "in_person", "phone")
MODE_LABELS = {
    "online": "Online",
    "in_person": "In person",
    "phone": "Phone",
}
STATUSES = ("scheduled", "rescheduled", "cancelled")
STATUS_LABELS = {
    "scheduled": "Scheduled",
    "rescheduled": "Rescheduled",
    "cancelled": "Cancelled",
}
STATUS_BADGES = {
    "scheduled": "badge-shortlisted",
    "rescheduled": "badge-under_review",
    "cancelled": "badge-rejected",
}
MEETING_DETAILS_LIMIT = 255


class InterviewStateError(ValueError):
    """Raised when an interview mutation is invalid for its current state."""


def _parse_scheduled_at(raw):
    text = (raw or "").strip()
    if not text:
        return None
    for fmt in ("%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    return None


class Interview:
    def __init__(self, interview_id, application_id, scheduled_at, mode,
                 meeting_details=None, status="scheduled",
                 replaces_interview_id=None, created_at=None):
        self.interview_id = interview_id
        self.application_id = application_id
        self.replaces_interview_id = replaces_interview_id
        self.scheduled_at = scheduled_at
        self.mode = mode
        self.meeting_details = meeting_details
        self.status = status
        self.created_at = created_at

    def mode_label(self):
        return MODE_LABELS.get(self.mode, (self.mode or "").replace("_", " ").title())

    def status_label(self):
        return STATUS_LABELS.get(self.status, (self.status or "scheduled").title())

    def status_badge_class(self):
        return STATUS_BADGES.get(self.status, "badge-neutral")

    def scheduled_display(self):
        if isinstance(self.scheduled_at, datetime):
            return self.scheduled_at.strftime("%d %b %Y, %H:%M")
        return str(self.scheduled_at or "")

    def scheduled_input_value(self):
        if isinstance(self.scheduled_at, datetime):
            return self.scheduled_at.strftime("%Y-%m-%dT%H:%M")
        return str(self.scheduled_at or "")[:16]

    @staticmethod
    def validate(scheduled_at_str, mode, meeting_details=""):
        """Validate interview date/time (must be future), mode, and meeting details."""
        errors = {}
        parsed_dt = _parse_scheduled_at(scheduled_at_str)
        if parsed_dt is None:
            errors["scheduled_at"] = "Enter a valid interview date and time."
        elif parsed_dt <= datetime.now():
            errors["scheduled_at"] = "Interview date and time must be in the future."

        clean_mode = (mode or "").strip().lower()
        if clean_mode not in MODES:
            errors["mode"] = "Choose a valid interview format (Online, In person, or Phone)."

        clean_details = (meeting_details or "").strip()
        if len(clean_details) > MEETING_DETAILS_LIMIT:
            errors["meeting_details"] = (
                f"Meeting details must be at most {MEETING_DETAILS_LIMIT} characters."
            )

        return (len(errors) == 0), errors, parsed_dt, (clean_details or None)

    # TODO(bonus): remove these zero-SQL compatibility shims after callers
    # and tests have migrated to InterviewRepository.
    @staticmethod
    def find_by_id(interview_id):
        from ..repositories.interview_repository import InterviewRepository

        return InterviewRepository().get_by_id(interview_id)

    @staticmethod
    def list_by_application(application_id):
        from ..repositories.interview_repository import InterviewRepository

        return InterviewRepository().list_by_application(application_id)

    @staticmethod
    def schedule(application_id, scheduled_at, mode, meeting_details=None):
        from ..repositories.interview_repository import InterviewRepository

        return InterviewRepository().schedule(
            application_id, scheduled_at, mode, meeting_details
        )

    @staticmethod
    def reschedule(interview_id, new_scheduled_at, mode, meeting_details=None):
        from ..repositories.interview_repository import InterviewRepository

        return InterviewRepository().reschedule(
            interview_id, new_scheduled_at, mode, meeting_details
        )

    @staticmethod
    def cancel(interview_id):
        from ..repositories.interview_repository import InterviewRepository

        return InterviewRepository().cancel(interview_id)
