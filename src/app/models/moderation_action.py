from ..db import get_db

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
    @staticmethod
    def record(admin_id, action_type, target_user_id=None, opportunity_id=None,
               report_id=None, action_note=None):
        if action_type not in ACTION_LABELS:
            raise ValueError(action_type)
        note = (action_note or "").strip()[:MAX_NOTE_LENGTH] or None
        db = get_db()
        with db.cursor() as cur:
            cur.execute(
                "INSERT INTO moderation_actions (admin_id, report_id, opportunity_id, "
                "target_user_id, action_type, action_note) VALUES (%s, %s, %s, %s, %s, %s)",
                (admin_id, report_id, opportunity_id, target_user_id, action_type, note),
            )
            action_id = cur.lastrowid
        db.commit()
        return action_id

    @staticmethod
    def list_recent(action_types, limit=10):
        db = get_db()
        placeholders = ", ".join(["%s"] * len(action_types))
        with db.cursor() as cur:
            cur.execute(
                "SELECT ma.action_id, ma.action_type, ma.action_note, ma.created_at, "
                "admin.full_name AS admin_name, target.full_name AS target_name, "
                "target.email AS target_email "
                "FROM moderation_actions ma "
                "JOIN users admin ON admin.user_id = ma.admin_id "
                "LEFT JOIN users target ON target.user_id = ma.target_user_id "
                f"WHERE ma.action_type IN ({placeholders}) "
                "ORDER BY ma.created_at DESC, ma.action_id DESC LIMIT %s",
                (*action_types, limit),
            )
            return cur.fetchall()
