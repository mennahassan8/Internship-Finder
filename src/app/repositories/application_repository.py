"""Storage for application writes owned by the withdrawal service."""

from __future__ import annotations

from .base_repository import BaseRepository


class ApplicationRepository(BaseRepository):
    """Parameterized SQL for application withdrawal and its audit trail."""

    def withdrawal_detail(self, application_id: int, student_profile_id: int,
                          user_id: int) -> dict | None:
        """Lock one owned application and return the fields the service needs."""
        return self._fetch_one(
            "SELECT a.current_status, o.title AS opportunity_title, "
            "ep.user_id AS employer_user_id, u.full_name AS student_name "
            "FROM applications a "
            "JOIN opportunities o ON o.opportunity_id = a.opportunity_id "
            "JOIN employer_profiles ep "
            "ON ep.employer_profile_id = o.employer_profile_id "
            "JOIN student_profiles sp "
            "ON sp.student_profile_id = a.student_profile_id "
            "JOIN users u ON u.user_id = sp.user_id "
            "WHERE a.application_id = %s AND a.student_profile_id = %s "
            "AND sp.user_id = %s FOR UPDATE",
            (application_id, student_profile_id, user_id),
        )

    def has_scheduled_interview(self, application_id: int) -> bool:
        """Return whether a scheduled interview blocks this withdrawal."""
        row = self._fetch_one(
            "SELECT 1 AS present FROM interviews "
            "WHERE application_id = %s AND status = 'scheduled' "
            "LIMIT 1 FOR UPDATE",
            (application_id,),
        )
        return row is not None

    def mark_withdrawn(self, application_id: int, student_profile_id: int,
                       old_status: str, *, commit: bool = True) -> int:
        """Set one owned, unchanged application to withdrawn."""
        result = self._execute(
            "UPDATE applications SET current_status = 'withdrawn' "
            "WHERE application_id = %s AND student_profile_id = %s "
            "AND current_status = %s",
            (application_id, student_profile_id, old_status),
            commit=commit,
        )
        return result.rowcount

    def record_status_change(self, application_id: int, old_status: str,
                             new_status: str, changed_by: int,
                             change_note: str | None = None, *,
                             commit: bool = True) -> int:
        """Append one application status-history row."""
        result = self._execute(
            "INSERT INTO application_status_history "
            "(application_id, changed_by, old_status, new_status, change_note) "
            "VALUES (%s, %s, %s, %s, %s)",
            (application_id, changed_by, old_status, new_status, change_note),
            commit=commit,
        )
        return int(result.lastrowid)
