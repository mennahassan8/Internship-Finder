from datetime import datetime

from ..db import get_db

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

    @staticmethod
    def add(application_id, old_status, new_status, changed_by,
            change_note=None, commit=True):
        db = get_db()
        with db.cursor() as cur:
            cur.execute(
                "INSERT INTO application_status_history "
                "(application_id, changed_by, old_status, new_status, change_note) "
                "VALUES (%s, %s, %s, %s, %s)",
                (application_id, changed_by, old_status or "", new_status, change_note),
            )
            history_id = cur.lastrowid
        if commit:
            db.commit()
        return history_id

    @staticmethod
    def list_by_application(application_id):
        db = get_db()
        with db.cursor() as cur:
            cur.execute(
                "SELECT h.history_id, h.application_id, h.changed_by, "
                "h.old_status, h.new_status, h.changed_at, h.change_note, "
                "u.full_name AS changed_by_name, u.role AS changed_by_role "
                "FROM application_status_history h "
                "LEFT JOIN users u ON u.user_id = h.changed_by "
                "WHERE h.application_id = %s "
                "ORDER BY h.changed_at ASC, h.history_id ASC",
                (application_id,),
            )
            rows = cur.fetchall()
        return [ApplicationStatusHistory(**row) for row in rows]
