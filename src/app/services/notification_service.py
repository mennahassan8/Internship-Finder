from ..models.notification import MAX_MESSAGE_LENGTH, TYPE_LABELS, Notification


class UnknownNotificationType(ValueError):
    pass


def notify(user_id, notification_type, message, *, db=None, commit=True):
    if notification_type not in TYPE_LABELS:
        raise UnknownNotificationType(notification_type)
    if not user_id:
        raise ValueError("A notification needs a recipient user_id.")
    text = " ".join(str(message).split())[:MAX_MESSAGE_LENGTH]
    if not text:
        raise ValueError("A notification needs a message.")
    if db is not None or not commit:
        return Notification.create(
            user_id, notification_type, text, db=db, commit=commit
        )
    return Notification.create(user_id, notification_type, text)
