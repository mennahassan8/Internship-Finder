"""Transactional application withdrawal for students.

The service owns the business rules and one transaction. All SQL stays in
``ApplicationRepository``; notification writes join the same connection with
``commit=False``.
"""

from __future__ import annotations

from ..models.application import Application, ApplicationWithdrawalError
from ..repositories.application_repository import ApplicationRepository
from .notification_service import notify


class ApplicationWithdrawalService:
    """Withdraw one owned application and record the change atomically."""

    def __init__(self, repo: ApplicationRepository | None = None) -> None:
        self._repo = repo

    def withdraw(self, application_id: int, student_profile_id: int,
                 user_id: int, *, db=None) -> bool:
        """Return True when withdrawn, False when the application is not found."""
        repo = self._repo or ApplicationRepository(db)
        connection = repo.db
        try:
            row = repo.withdrawal_detail(
                application_id, student_profile_id, user_id
            )
            if row is None:
                repo.rollback()
                return False

            old_status = row.get("current_status")
            if not Application.is_withdrawable(old_status):
                raise ApplicationWithdrawalError(
                    "This application can no longer be withdrawn."
                )
            if repo.has_scheduled_interview(application_id):
                raise ApplicationWithdrawalError(
                    "You cannot withdraw an application after an interview "
                    "has been scheduled."
                )

            changed = repo.mark_withdrawn(
                application_id, student_profile_id, old_status, commit=False
            )
            if changed != 1:
                raise ApplicationWithdrawalError(
                    "This application has changed. Refresh and try again."
                )

            repo.record_status_change(
                application_id, old_status, "withdrawn", user_id,
                "Application withdrawn by student", commit=False,
            )
            notify(
                row.get("employer_user_id"),
                "application_withdrawn",
                f"{row.get('student_name') or 'A student'} withdrew their "
                f"application for {row.get('opportunity_title') or 'an opportunity'}.",
                db=connection,
                commit=False,
            )
            repo.commit()
            return True
        except Exception:
            repo.rollback()
            raise
