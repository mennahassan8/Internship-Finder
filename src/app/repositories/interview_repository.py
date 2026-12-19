"""Persistence operations for interviews."""

from __future__ import annotations

from ..models.interview import Interview, InterviewStateError
from .base_repository import BaseRepository


class InterviewRepository(BaseRepository):
    def get_by_id(self, interview_id: int) -> Interview | None:
        row = self._fetch_one(
            "SELECT * FROM interviews WHERE interview_id = %s",
            (interview_id,),
        )
        return self._build(Interview, row)

    def list_by_application(self, application_id: int) -> list[Interview]:
        rows = self._fetch_all(
            "SELECT * FROM interviews WHERE application_id = %s "
            "ORDER BY scheduled_at DESC, interview_id DESC",
            (application_id,),
        )
        return self._build_many(Interview, rows)

    def schedule(
        self,
        application_id: int,
        scheduled_at,
        mode: str,
        meeting_details: str | None = None,
    ) -> int:
        try:
            application = self._fetch_one(
                "SELECT current_status FROM applications "
                "WHERE application_id = %s FOR UPDATE",
                (application_id,),
            )
            if application is None or application["current_status"] != "shortlisted":
                raise InterviewStateError(
                    "Interviews can only be scheduled for shortlisted applications."
                )

            result = self._execute(
                "INSERT INTO interviews "
                "(application_id, scheduled_at, mode, meeting_details, status) "
                "VALUES (%s, %s, %s, %s, 'scheduled')",
                (application_id, scheduled_at, mode, meeting_details),
                commit=False,
            )
            self.commit()
            return int(result.lastrowid)
        except Exception:
            self.rollback()
            raise

    def reschedule(
        self,
        interview_id: int,
        new_scheduled_at,
        mode: str,
        meeting_details: str | None = None,
    ) -> int:
        try:
            reference = self._fetch_one(
                "SELECT application_id FROM interviews WHERE interview_id = %s",
                (interview_id,),
            )
            if reference is None:
                raise InterviewStateError("Interview not found.")

            application = self._fetch_one(
                "SELECT current_status FROM applications "
                "WHERE application_id = %s FOR UPDATE",
                (reference["application_id"],),
            )
            interview = self._fetch_one(
                "SELECT status FROM interviews WHERE interview_id = %s FOR UPDATE",
                (interview_id,),
            )
            if application is None or application["current_status"] != "shortlisted":
                raise InterviewStateError(
                    "Only shortlisted applications can have a scheduled interview."
                )
            if interview is None or interview["status"] != "scheduled":
                raise InterviewStateError("Only a scheduled interview can be rescheduled.")

            self._execute(
                "UPDATE interviews SET status = 'rescheduled' "
                "WHERE interview_id = %s",
                (interview_id,),
                commit=False,
            )
            result = self._execute(
                "INSERT INTO interviews "
                "(application_id, replaces_interview_id, scheduled_at, mode, "
                "meeting_details, status) "
                "VALUES (%s, %s, %s, %s, %s, 'scheduled')",
                (
                    reference["application_id"], interview_id, new_scheduled_at,
                    mode, meeting_details,
                ),
                commit=False,
            )
            self.commit()
            return int(result.lastrowid)
        except Exception:
            self.rollback()
            raise

    def cancel(self, interview_id: int) -> None:
        try:
            reference = self._fetch_one(
                "SELECT application_id FROM interviews WHERE interview_id = %s",
                (interview_id,),
            )
            if reference is None:
                raise InterviewStateError("Interview not found.")

            self._fetch_one(
                "SELECT application_id FROM applications "
                "WHERE application_id = %s FOR UPDATE",
                (reference["application_id"],),
            )
            interview = self._fetch_one(
                "SELECT status FROM interviews WHERE interview_id = %s FOR UPDATE",
                (interview_id,),
            )
            if interview is None or interview["status"] != "scheduled":
                raise InterviewStateError("Only a scheduled interview can be cancelled.")

            self._execute(
                "UPDATE interviews SET status = 'cancelled' WHERE interview_id = %s",
                (interview_id,),
                commit=False,
            )
            self.commit()
        except Exception:
            self.rollback()
            raise
