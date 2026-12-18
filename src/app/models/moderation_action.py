"""Domain object for the moderation audit log (no SQL in this module)."""

ACTION_LABELS = {
    "approve_employer": "Approved employer",
    "reject_employer": "Rejected employer",
    "hide_listing": "Hid listing",
    "dismiss_report": "Dismissed report",
    "suspend": "Suspended account",
    "reactivate": "Reactivated account",
}
MAX_NOTE_LENGTH = 255


class ModerationAction:
    """One audit-log entry, used by the admin templates."""

    def __init__(self, action_id=None, admin_id=None, action_type=None,
                 target_user_id=None, opportunity_id=None, report_id=None,
                 action_note=None, created_at=None, admin_name=None,
                 target_name=None, target_email=None, opportunity_title=None):
        self.action_id = action_id
        self.admin_id = admin_id
        self.action_type = action_type
        self.target_user_id = target_user_id
        self.opportunity_id = opportunity_id
        self.report_id = report_id
        self.action_note = action_note
        self.created_at = created_at
        self.admin_name = admin_name
        self.target_name = target_name
        self.target_email = target_email
        self.opportunity_title = opportunity_title

    def action_label(self):
        return ACTION_LABELS.get(self.action_type, self.action_type or "")

    # The methods below are zero-SQL compatibility shims for callers that have
    # not migrated yet. New code must call ModerationActionRepository directly.

    @staticmethod
    def record(admin_id, action_type, target_user_id=None, opportunity_id=None,
               report_id=None, action_note=None, *, db=None, commit=True):
        # TODO(bonus): remove once callers use the repository
        from ..repositories.moderation_action_repository import ModerationActionRepository

        return ModerationActionRepository(db).record(
            admin_id, action_type, target_user_id=target_user_id,
            opportunity_id=opportunity_id, report_id=report_id,
            action_note=action_note, commit=commit,
        )

    @staticmethod
    def list_recent(action_types, limit=10):
        # TODO(bonus): remove once callers use the repository
        from ..repositories.moderation_action_repository import ModerationActionRepository

        return ModerationActionRepository().list_recent(action_types, limit)
