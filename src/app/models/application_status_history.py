from datetime import datetime

STATUS_LABELS = {
    "": "Initial",
    "submitted": "Submitted",
    "under_review": "Under Review",
    "shortlisted": "Shortlisted",
    "accepted": "Accepted",
    "rejected": "Rejected",
    "withdrawn": "Withdrawn",
}


class ApplicationStatusHistory:
    def __init__(self, history_id, application_id, changed_by, old_status,
                 new_status, changed_at=None, change_note=None,
                 changed_by_name=None, changed_by_role=None):
        self.history_id = history_id
        self.application_id = application_id
        self.changed_by = changed_by
        self.old_status = old_status or ""
        self.new_status = new_status
        self.changed_at = changed_at
        self.change_note = change_note
        self.changed_by_name = changed_by_name
        self.changed_by_role = changed_by_role

    def old_status_label(self):
        return STATUS_LABELS.get(self.old_status, self.old_status.replace("_", " ").title())

    def new_status_label(self):
        return STATUS_LABELS.get(self.new_status, self.new_status.replace("_", " ").title())

    def changed_display(self):
        if not self.changed_at:
            return "Just now"
        if isinstance(self.changed_at, datetime):
            return self.changed_at.strftime("%d %b %Y, %H:%M")
        return str(self.changed_at)

    # TODO(bonus): remove these zero-SQL compatibility shims after callers
    # and tests have migrated to ApplicationStatusHistoryRepository.
    @staticmethod
    def add(application_id, old_status, new_status, changed_by,
            change_note=None, commit=True):
        from ..repositories.application_status_history_repository import (
            ApplicationStatusHistoryRepository,
        )

        return ApplicationStatusHistoryRepository().add(
            application_id, old_status, new_status, changed_by, change_note,
            commit=commit,
        )

    @staticmethod
    def list_by_application(application_id):
        from ..repositories.application_status_history_repository import (
            ApplicationStatusHistoryRepository,
        )

        return ApplicationStatusHistoryRepository().list_by_application(application_id)
