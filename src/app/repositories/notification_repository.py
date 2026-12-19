from __future__ import annotations

from ..models.notification import Notification
from .base_repository import BaseRepository


class NotificationRepository(BaseRepository):

    def create(self, user_id: int, notification_type: str, message: str,
               *, commit: bool = True) -> int:
        result = self._execute(
            "INSERT INTO notifications (user_id, message, notification_type) "
            "VALUES (%s, %s, %s)",
            (user_id, message, notification_type), commit=commit,
        )
        return int(result.lastrowid)

    def list_for_user(self, user_id: int) -> list[Notification]:
        rows = self._fetch_all(
            "SELECT * FROM notifications WHERE user_id = %s "
            "ORDER BY read_at IS NULL DESC, created_at DESC, notification_id DESC",
            (user_id,),
        )
        return self._build_many(Notification, rows)

    def unread_count(self, user_id: int) -> int:
        row = self._fetch_one(
            "SELECT COUNT(*) AS total FROM notifications "
            "WHERE user_id = %s AND read_at IS NULL",
            (user_id,),
        )
        return int(row["total"]) if row else 0

    def find_for_user(self, notification_id: int, user_id: int) -> Notification | None:
        row = self._fetch_one(
            "SELECT * FROM notifications WHERE notification_id = %s AND user_id = %s",
            (notification_id, user_id),
        )
        return self._build(Notification, row)

    def mark_read(self, notification_id: int, user_id: int, *, commit: bool = True) -> int:
        return self._execute(
            "UPDATE notifications SET read_at = NOW() "
            "WHERE notification_id = %s AND user_id = %s AND read_at IS NULL",
            (notification_id, user_id), commit=commit,
        ).rowcount

    def mark_all_read(self, user_id: int, *, commit: bool = True) -> int:
        return self._execute(
            "UPDATE notifications SET read_at = NOW() "
            "WHERE user_id = %s AND read_at IS NULL",
            (user_id,), commit=commit,
        ).rowcount
