from ..db import get_db

TYPE_LABELS = {
    "application_submitted": "New application",
    "application_status": "Application update",
    "application_withdrawn": "Application withdrawn",
    "interview_scheduled": "Interview scheduled",
    "interview_changed": "Interview changed",
    "interview_cancelled": "Interview cancelled",
    "employer_approved": "Account approved",
    "employer_rejected": "Account rejected",
    "listing_hidden": "Listing hidden",
}
MAX_MESSAGE_LENGTH = 255


class Notification:
    def __init__(self, notification_id, user_id, message, notification_type,
                 created_at=None, read_at=None):
        self.notification_id = notification_id
        self.user_id = user_id
        self.message = message
        self.notification_type = notification_type
        self.created_at = created_at
        self.read_at = read_at

    def is_unread(self):
        return self.read_at is None

    def type_label(self):
        return TYPE_LABELS.get(self.notification_type, "Notification")

    @staticmethod
    def create(user_id, notification_type, message, *, db=None, commit=True):
        conn = db or get_db()
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO notifications (user_id, message, notification_type) "
                "VALUES (%s, %s, %s)",
                (user_id, message, notification_type),
            )
            notification_id = cur.lastrowid
        if commit:
            conn.commit()
        return notification_id

    @staticmethod
    def list_for_user(user_id):
        db = get_db()
        with db.cursor() as cur:
            cur.execute(
                "SELECT * FROM notifications WHERE user_id = %s "
                "ORDER BY read_at IS NULL DESC, created_at DESC, notification_id DESC",
                (user_id,),
            )
            rows = cur.fetchall()
        return [Notification(**row) for row in rows]

    @staticmethod
    def unread_count(user_id):
        db = get_db()
        with db.cursor() as cur:
            cur.execute(
                "SELECT COUNT(*) AS total FROM notifications "
                "WHERE user_id = %s AND read_at IS NULL",
                (user_id,),
            )
            row = cur.fetchone()
        return row["total"] if row else 0

    @staticmethod
    def find_for_user(notification_id, user_id):
        db = get_db()
        with db.cursor() as cur:
            cur.execute(
                "SELECT * FROM notifications WHERE notification_id = %s AND user_id = %s",
                (notification_id, user_id),
            )
            row = cur.fetchone()
        return Notification(**row) if row else None

    @staticmethod
    def mark_read(notification_id, user_id):
        db = get_db()
        with db.cursor() as cur:
            cur.execute(
                "UPDATE notifications SET read_at = NOW() "
                "WHERE notification_id = %s AND user_id = %s AND read_at IS NULL",
                (notification_id, user_id),
            )
        db.commit()

    @staticmethod
    def mark_all_read(user_id):
        db = get_db()
        with db.cursor() as cur:
            cur.execute(
                "UPDATE notifications SET read_at = NOW() "
                "WHERE user_id = %s AND read_at IS NULL",
                (user_id,),
            )
            changed = cur.rowcount
        db.commit()
        return changed
