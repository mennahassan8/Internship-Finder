"""Persistence operations for applications and their related views."""

from __future__ import annotations

from typing import Any

import pymysql

from ..models.application import (
    ACTIVE_STATUSES,
    APPLICANT_SORT_MAP,
    Application,
    ApplicationWithdrawalError,
    DuplicateApplicationError,
    STATUSES,
    _format_dt,
)
from ..models.application_status_history import STATUS_LABELS
from ..models.opportunity import REMOTE_LABELS, TYPE_LABELS
from ..models.student_profile import StudentProfile
from .base_repository import BaseRepository


class ApplicationRepository(BaseRepository):
    """Reads and writes applications, returning domain objects and view bundles."""

    def exists(self, student_profile_id: int, opportunity_id: int) -> bool:
        return self._fetch_one(
            "SELECT 1 FROM applications "
            "WHERE student_profile_id = %s AND opportunity_id = %s LIMIT 1",
            (student_profile_id, opportunity_id),
        ) is not None

    def find_by_student_and_opportunity(
        self, student_profile_id: int, opportunity_id: int
    ) -> Application | None:
        row = self._fetch_one(
            "SELECT * FROM applications "
            "WHERE student_profile_id = %s AND opportunity_id = %s LIMIT 1",
            (student_profile_id, opportunity_id),
        )
        return self._build(Application, row)

    def get_by_id(self, application_id: int) -> Application | None:
        row = self._fetch_one(
            "SELECT * FROM applications WHERE application_id = %s",
            (application_id,),
        )
        return self._build(Application, row)

    def create(
        self,
        student_profile_id: int,
        opportunity_id: int,
        cv_id: int | None,
        cover_message: str | None,
        user_id: int,
    ) -> int:
        from .application_status_history_repository import (
            ApplicationStatusHistoryRepository,
        )

        try:
            result = self._execute(
                "INSERT INTO applications "
                "(student_profile_id, opportunity_id, cv_id, cover_message, current_status) "
                "VALUES (%s, %s, %s, %s, 'submitted')",
                (student_profile_id, opportunity_id, cv_id, cover_message or None),
                commit=False,
            )
            application_id = int(result.lastrowid)
            ApplicationStatusHistoryRepository(self.db).add(
                application_id=application_id,
                old_status="",
                new_status="submitted",
                changed_by=user_id,
                change_note="Application submitted",
                commit=False,
            )
            self.commit()
            return application_id
        except pymysql.err.IntegrityError as exc:
            self.rollback()
            raise DuplicateApplicationError(
                "You have already applied to this opportunity."
            ) from exc
        except Exception:
            self.rollback()
            raise

    def applied_opportunity_ids(self, student_profile_id: int) -> set[int]:
        rows = self._fetch_all(
            "SELECT opportunity_id FROM applications WHERE student_profile_id = %s",
            (student_profile_id,),
        )
        return {row["opportunity_id"] for row in rows}

    def list_by_student(self, student_profile_id: int) -> list[dict[str, Any]]:
        rows = self._fetch_all(
            "SELECT a.application_id, a.student_profile_id, a.opportunity_id, "
            "a.cv_id, a.cover_message, a.current_status, a.submitted_at, "
            "o.title AS opportunity_title, o.type AS opportunity_type, "
            "o.location AS opportunity_location, o.remote_status, "
            "o.deadline, o.status AS opportunity_status, "
            "ep.organization_name, c.file_name AS cv_file_name, "
            "(SELECT MAX(h.changed_at) FROM application_status_history h "
            "WHERE h.application_id = a.application_id) AS last_updated_at "
            "FROM applications a "
            "JOIN opportunities o ON o.opportunity_id = a.opportunity_id "
            "JOIN employer_profiles ep ON ep.employer_profile_id = o.employer_profile_id "
            "LEFT JOIN cvs c ON c.cv_id = a.cv_id "
            "WHERE a.student_profile_id = %s "
            "ORDER BY a.submitted_at DESC, a.application_id DESC",
            (student_profile_id,),
        )
        results = []
        for row in rows:
            status = row["current_status"]
            updated_at = row.get("last_updated_at") or row["submitted_at"]
            results.append({
                "application_id": row["application_id"],
                "opportunity_id": row["opportunity_id"],
                "title": row["opportunity_title"],
                "organization_name": row["organization_name"],
                "type_label": TYPE_LABELS.get(
                    row["opportunity_type"],
                    row["opportunity_type"] or "Opportunity",
                ),
                "remote_label": REMOTE_LABELS.get(row["remote_status"], ""),
                "location": row["opportunity_location"] or "",
                "opportunity_status": row["opportunity_status"],
                "current_status": status,
                "status": status,
                "status_label": STATUS_LABELS.get(
                    status, status.replace("_", " ").title()
                ),
                "status_badge_class": f"badge-{status}",
                "submitted_at": row["submitted_at"],
                "submitted_display": _format_dt(row["submitted_at"]),
                "updated": _format_dt(updated_at),
                "cv_id": row["cv_id"],
                "cv_file_name": row["cv_file_name"],
                "cover_message": row["cover_message"],
            })
        return results

    def _safe_interviews(self, application_id: int) -> list:
        from .interview_repository import InterviewRepository

        try:
            return InterviewRepository(self.db).list_by_application(application_id)
        except pymysql.err.ProgrammingError:
            return []

    def find_detail_for_student(
        self, application_id: int, student_profile_id: int
    ) -> dict[str, Any] | None:
        row = self._fetch_one(
            "SELECT * FROM applications "
            "WHERE application_id = %s AND student_profile_id = %s LIMIT 1",
            (application_id, student_profile_id),
        )
        if row is None:
            return None

        application = Application(**row)
        from .cv_repository import CVRepository
        from .employer_profile_repository import EmployerProfileRepository
        from .opportunity_repository import OpportunityRepository
        from .application_status_history_repository import (
            ApplicationStatusHistoryRepository,
        )

        opportunity_repository = OpportunityRepository(self.db)
        opportunity_bundle = opportunity_repository.find_public(
            application.opportunity_id
        )
        if opportunity_bundle is None:
            opportunity = opportunity_repository.get_by_id(application.opportunity_id)
            organization = None
            if opportunity is not None:
                profile = EmployerProfileRepository(self.db).get_by_id(
                    opportunity.employer_profile_id
                )
                if profile is not None:
                    organization = {
                        "employer_profile_id": profile.employer_profile_id,
                        "organization_name": profile.organization_name,
                        "industry": profile.industry,
                        "location": profile.location,
                        "website": profile.website,
                        "contact_email": profile.contact_email,
                    }
        else:
            opportunity = opportunity_bundle["opportunity"]
            organization = opportunity_bundle["organization"]

        cv = (
            CVRepository(self.db).get_by_id(application.cv_id)
            if application.cv_id else None
        )
        history = ApplicationStatusHistoryRepository(self.db).list_by_application(
            application.application_id
        )
        return {
            "application": application,
            "opportunity": opportunity,
            "organization": organization or {},
            "cv": cv,
            "history": history,
            "interviews": self._safe_interviews(application.application_id),
        }

    def recent_for_dashboard(
        self, student_profile_id: int, limit: int = 5
    ) -> tuple[int, list[dict[str, Any]]]:
        items = self.list_by_student(student_profile_id)
        active_count = sum(
            1 for item in items if item["current_status"] in ACTIVE_STATUSES
        )
        return active_count, items[:limit]

    def list_by_opportunity(
        self, opportunity_id: int, status: str = "", sort: str = "newest"
    ) -> list[dict[str, Any]]:
        sql = (
            "SELECT a.application_id, a.student_profile_id, a.opportunity_id, "
            "a.cv_id, a.current_status, a.submitted_at, u.full_name AS student_name, "
            "sp.university, sp.program, sp.graduation_year, c.file_name AS cv_file_name "
            "FROM applications a JOIN student_profiles sp "
            "ON sp.student_profile_id = a.student_profile_id "
            "JOIN users u ON u.user_id = sp.user_id "
            "LEFT JOIN cvs c ON c.cv_id = a.cv_id "
            "WHERE a.opportunity_id = %s "
        )
        params: list[Any] = [opportunity_id]
        if status in STATUSES:
            sql += "AND a.current_status = %s "
            params.append(status)
        sql += "ORDER BY " + APPLICANT_SORT_MAP.get(
            sort, APPLICANT_SORT_MAP["newest"]
        )
        rows = self._fetch_all(sql, params)
        return [Application.format_applicant_summary(row) for row in rows]

    def find_detail_for_employer(
        self, application_id: int, employer_profile_id: int
    ) -> dict[str, Any] | None:
        row = self._fetch_one(
            "SELECT a.* FROM applications a JOIN opportunities o "
            "ON o.opportunity_id = a.opportunity_id "
            "WHERE a.application_id = %s AND o.employer_profile_id = %s LIMIT 1",
            (application_id, employer_profile_id),
        )
        if row is None:
            return None

        application = Application(**row)
        profile_row = self._fetch_one(
            "SELECT * FROM student_profiles WHERE student_profile_id = %s LIMIT 1",
            (application.student_profile_id,),
        )
        student_profile = (
            StudentProfile(**profile_row) if profile_row is not None else None
        )
        student_name = "Student"
        if student_profile is not None:
            user_row = self._fetch_one(
                "SELECT full_name FROM users WHERE user_id = %s LIMIT 1",
                (student_profile.user_id,),
            )
            if user_row is not None:
                student_name = user_row.get("full_name") or student_name

        from .application_status_history_repository import (
            ApplicationStatusHistoryRepository,
        )
        from .cv_repository import CVRepository
        from .opportunity_repository import OpportunityRepository

        opportunity = OpportunityRepository(self.db).get_by_id(
            application.opportunity_id
        )
        cv = (
            CVRepository(self.db).get_by_id(application.cv_id)
            if application.cv_id else None
        )
        return {
            "application": application,
            "opportunity": opportunity,
            "student_name": student_name,
            "student_user_id": (
                student_profile.user_id if student_profile is not None else None
            ),
            "student_profile": student_profile,
            "cv": cv,
            "history": ApplicationStatusHistoryRepository(self.db).list_by_application(
                application.application_id
            ),
            "interviews": self._safe_interviews(application.application_id),
        }

    def change_status(
        self,
        application_id: int,
        new_status: str,
        changed_by: int,
        change_note: str | None = None,
    ) -> tuple[str, str]:
        from .application_status_history_repository import (
            ApplicationStatusHistoryRepository,
        )

        try:
            row = self._fetch_one(
                "SELECT current_status FROM applications "
                "WHERE application_id = %s FOR UPDATE",
                (application_id,),
            )
            if row is None:
                raise ValueError("Application not found.")

            old_status = row["current_status"]
            if not Application.is_transition_allowed(old_status, new_status):
                raise ValueError("Invalid application status transition.")

            self._execute(
                "UPDATE applications SET current_status = %s WHERE application_id = %s",
                (new_status, application_id),
                commit=False,
            )
            ApplicationStatusHistoryRepository(self.db).add(
                application_id=application_id,
                old_status=old_status,
                new_status=new_status,
                changed_by=changed_by,
                change_note=change_note or None,
                commit=False,
            )
            self.commit()
            return old_status, new_status
        except Exception:
            self.rollback()
            raise

    def withdraw(
        self, application_id: int, student_profile_id: int, user_id: int
    ) -> bool:
        from ..services.notification_service import notify
        from .application_status_history_repository import (
            ApplicationStatusHistoryRepository,
        )

        try:
            row = self._fetch_one(
                "SELECT a.current_status, o.title AS opportunity_title, "
                "ep.user_id AS employer_user_id, u.full_name AS student_name "
                "FROM applications a "
                "JOIN opportunities o ON o.opportunity_id = a.opportunity_id "
                "JOIN employer_profiles ep ON ep.employer_profile_id = o.employer_profile_id "
                "JOIN student_profiles sp ON sp.student_profile_id = a.student_profile_id "
                "JOIN users u ON u.user_id = sp.user_id "
                "WHERE a.application_id = %s AND a.student_profile_id = %s "
                "AND sp.user_id = %s "
                "FOR UPDATE",
                (application_id, student_profile_id, user_id),
            )
            if row is None:
                self.rollback()
                return False

            old_status = row["current_status"]
            if not Application.is_withdrawable(old_status):
                raise ApplicationWithdrawalError(
                    "This application can no longer be withdrawn."
                )

            scheduled_interview = self._fetch_one(
                "SELECT 1 FROM interviews "
                "WHERE application_id = %s AND status = 'scheduled' "
                "LIMIT 1 FOR UPDATE",
                (application_id,),
            )
            if scheduled_interview is not None:
                raise ApplicationWithdrawalError(
                    "You cannot withdraw an application after an interview has been scheduled."
                )

            result = self._execute(
                "UPDATE applications SET current_status = 'withdrawn' "
                "WHERE application_id = %s AND student_profile_id = %s "
                "AND current_status = %s",
                (application_id, student_profile_id, old_status),
                commit=False,
            )
            if result.rowcount != 1:
                raise ApplicationWithdrawalError(
                    "This application has changed. Refresh and try again."
                )

            ApplicationStatusHistoryRepository(self.db).add(
                application_id=application_id,
                old_status=old_status,
                new_status="withdrawn",
                changed_by=user_id,
                change_note="Application withdrawn by student",
                commit=False,
            )
            notify(
                row["employer_user_id"],
                "application_withdrawn",
                f"{row['student_name']} withdrew their application for "
                f"{row['opportunity_title']}.",
                db=self.db,
                commit=False,
            )
            self.commit()
            return True
        except ApplicationWithdrawalError:
            self.rollback()
            raise
        except Exception:
            self.rollback()
            raise
