from datetime import datetime

from ..utils.constants import REPORT_REASONS

STATUSES = ("open", "dismissed", "actioned")
STATUS_LABELS = {
    "open": "Open",
    "dismissed": "Dismissed",
    "actioned": "Actioned",
}
STATUS_BADGES = {
    "open": "badge-submitted",
    "dismissed": "badge-neutral",
    "actioned": "badge-rejected",
}
REASON_LABELS = {
    "suspicious_scam": "Suspicious or scam",
    "misleading_information": "Misleading information",
    "inappropriate_content": "Inappropriate content",
    "discriminatory": "Discriminatory",
    "other": "Other",
}
REASONS = tuple(REPORT_REASONS)


def _format_dt(value):
    if not value:
        return "Recently"
    if isinstance(value, datetime):
        return value.strftime("%d %b %Y, %H:%M")
    return str(value)


class Report:
    """User-submitted concern about a public opportunity listing (FR-27/28)."""

    def __init__(self, report_id, reporter_user_id, opportunity_id, reason,
                 description=None, status="open", created_at=None, resolved_at=None):
        self.report_id = report_id
        self.reporter_user_id = reporter_user_id
        self.opportunity_id = opportunity_id
        self.reason = reason
        self.description = description
        self.status = status
        self.created_at = created_at
        self.resolved_at = resolved_at

    def reason_label(self):
        return REASON_LABELS.get(self.reason, (self.reason or "other").replace("_", " ").title())

    def status_label(self):
        return STATUS_LABELS.get(self.status, (self.status or "open").title())

    def status_badge_class(self):
        return STATUS_BADGES.get(self.status, "badge-neutral")

    def is_open(self):
        return self.status == "open"

    def created_display(self):
        return _format_dt(self.created_at)

    def resolved_display(self):
        return _format_dt(self.resolved_at) if self.resolved_at else ""

    # The methods below are zero-SQL compatibility shims for callers that have
    # not migrated yet. New code must call ReportRepository directly.

    @staticmethod
    def create(reporter_user_id, opportunity_id, reason, description=None,
               *, db=None, commit=True):
        # TODO(bonus): remove once callers use the repository
        from ..repositories.report_repository import ReportRepository

        return ReportRepository(db).create(
            reporter_user_id, opportunity_id, reason, description, commit=commit
        )

    @staticmethod
    def find_by_id(report_id):
        # TODO(bonus): remove once callers use the repository
        from ..repositories.report_repository import ReportRepository

        return ReportRepository().get_by_id(report_id)

    @staticmethod
    def has_open_report(reporter_user_id, opportunity_id):
        # TODO(bonus): remove once callers use the repository
        from ..repositories.report_repository import ReportRepository

        return ReportRepository().has_open_report(reporter_user_id, opportunity_id)

    @staticmethod
    def list_open():
        # TODO(bonus): remove once callers use the repository
        from ..repositories.report_repository import ReportRepository

        return ReportRepository().list_open()

    @staticmethod
    def find_detail(report_id):
        # TODO(bonus): remove once callers use the repository
        from ..repositories.report_repository import ReportRepository

        return ReportRepository().find_detail(report_id)

    @staticmethod
    def resolve(report_id, status, *, db=None, commit=True):
        # TODO(bonus): remove once callers use the repository
        from ..repositories.report_repository import ReportRepository

        return ReportRepository(db).resolve(report_id, status, commit=commit)

    @staticmethod
    def resolve_open_for_opportunity(opportunity_id, status="actioned",
                                     *, exclude_report_id=None, db=None, commit=True):
        # TODO(bonus): remove once callers use the repository
        from ..repositories.report_repository import ReportRepository

        return ReportRepository(db).resolve_open_for_opportunity(
            opportunity_id, status, exclude_report_id=exclude_report_id, commit=commit
        )
