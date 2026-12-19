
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
    def _repo(db=None):
        from ..repositories.notification_repository import NotificationRepository

        return NotificationRepository(db)

    @staticmethod
    def create(user_id, notification_type, message, *, db=None, commit=True):
        return Notification._repo(db).create(user_id, notification_type, message, commit=commit)

    @staticmethod
    def list_for_user(user_id):
        return Notification._repo().list_for_user(user_id)

    @staticmethod
    def unread_count(user_id):
        return Notification._repo().unread_count(user_id)

    @staticmethod
    def find_for_user(notification_id, user_id):
        return Notification._repo().find_for_user(notification_id, user_id)

    @staticmethod
    def mark_read(notification_id, user_id):
        Notification._repo().mark_read(notification_id, user_id)

    @staticmethod
    def mark_all_read(user_id):
        return Notification._repo().mark_all_read(user_id)
