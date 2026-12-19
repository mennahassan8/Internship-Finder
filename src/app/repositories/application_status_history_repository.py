"""Persistence operations for application status history."""

from __future__ import annotations

from ..models.application_status_history import ApplicationStatusHistory
from .base_repository import BaseRepository


class ApplicationStatusHistoryRepository(BaseRepository):
    def add(
        self,
        application_id: int,
        old_status: str,
        new_status: str,
        changed_by: int,
        change_note: str | None = None,
        *,
        commit: bool = True,
    ) -> int:
        result = self._execute(
            "INSERT INTO application_status_history "
            "(application_id, changed_by, old_status, new_status, change_note) "
            "VALUES (%s, %s, %s, %s, %s)",
            (application_id, changed_by, old_status or "", new_status, change_note),
            commit=commit,
        )
        return int(result.lastrowid)

    def list_by_application(
        self, application_id: int
    ) -> list[ApplicationStatusHistory]:
        rows = self._fetch_all(
            "SELECT h.history_id, h.application_id, h.changed_by, "
            "h.old_status, h.new_status, h.changed_at, h.change_note, "
            "u.full_name AS changed_by_name, u.role AS changed_by_role "
            "FROM application_status_history h "
            "LEFT JOIN users u ON u.user_id = h.changed_by "
            "WHERE h.application_id = %s "
            "ORDER BY h.changed_at ASC, h.history_id ASC",
            (application_id,),
        )
        return self._build_many(ApplicationStatusHistory, rows)
