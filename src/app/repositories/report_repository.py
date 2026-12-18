"""Storage for opportunity reports and the moderator's joined views."""

from __future__ import annotations

from typing import Any

from ..models.opportunity import OPPORTUNITY_COLUMNS, Opportunity
from ..models.report import REASON_LABELS, Report
from .base_repository import BaseRepository

RESOLVED_STATUSES = ("dismissed", "actioned")


class ReportRepository(BaseRepository):
    """All SQL for reports; returns Report models inside display bundles."""

    def create(
        self,
        reporter_user_id: int,
        opportunity_id: int,
        reason: str,
        description: str | None = None,
        *,
        commit: bool = True,
    ) -> int:
        if reason not in REASON_LABELS:
            raise ValueError(f"Unknown report reason: {reason}")
        result = self._execute(
            "INSERT INTO reports (reporter_user_id, opportunity_id, reason, description, status) "
            "VALUES (%s, %s, %s, %s, 'open')",
            (reporter_user_id, opportunity_id, reason, description or None),
            commit=commit,
        )
        return int(result.lastrowid)

    def get_by_id(self, report_id: int) -> Report | None:
        row = self._fetch_one(
            "SELECT * FROM reports WHERE report_id = %s", (report_id,)
        )
        return self._build(Report, row)

    def has_open_report(self, reporter_user_id: int, opportunity_id: int) -> bool:
        row = self._fetch_one(
            "SELECT 1 FROM reports "
            "WHERE reporter_user_id = %s AND opportunity_id = %s AND status = 'open' "
            "LIMIT 1",
            (reporter_user_id, opportunity_id),
        )
        return row is not None

    def list_open(self) -> list[dict[str, Any]]:
        rows = self._fetch_all(
            "SELECT r.report_id, r.reporter_user_id, r.opportunity_id, r.reason, "
            "r.description, r.status, r.created_at, r.resolved_at, "
            "o.title AS opportunity_title, o.status AS opportunity_status, "
            "ep.organization_name AS employer_name, ep.user_id AS employer_user_id, "
            "u.full_name AS reporter_name, u.email AS reporter_email "
            "FROM reports r "
            "JOIN opportunities o ON o.opportunity_id = r.opportunity_id "
            "JOIN employer_profiles ep ON ep.employer_profile_id = o.employer_profile_id "
            "JOIN users u ON u.user_id = r.reporter_user_id "
            "WHERE r.status = 'open' "
            "ORDER BY r.created_at DESC, r.report_id DESC"
        )
        return [
            {
                "report": Report(
                    report_id=row["report_id"],
                    reporter_user_id=row["reporter_user_id"],
                    opportunity_id=row["opportunity_id"],
                    reason=row["reason"],
                    description=row.get("description"),
                    status=row["status"],
                    created_at=row.get("created_at"),
                    resolved_at=row.get("resolved_at"),
                ),
                "opportunity_title": row["opportunity_title"],
                "opportunity_status": row["opportunity_status"],
                "employer_name": row["employer_name"],
                "employer_user_id": row["employer_user_id"],
                "reporter_name": row["reporter_name"],
                "reporter_email": row["reporter_email"],
            }
            for row in rows
        ]

    def find_detail(self, report_id: int) -> dict[str, Any] | None:
        row = self._fetch_one(
            "SELECT r.report_id, r.reporter_user_id, "
            "r.opportunity_id AS report_opportunity_id, r.reason, r.description, "
            "r.status AS report_status, r.created_at AS report_created_at, "
            "r.resolved_at AS report_resolved_at, "
            + ", ".join(f"o.{col} AS opp_{col}" for col in OPPORTUNITY_COLUMNS) + ", "
            "ep.employer_profile_id AS ep_id, ep.user_id AS employer_user_id, "
            "ep.organization_name, ep.industry AS employer_industry, "
            "ep.location AS employer_location, "
            "u.full_name AS reporter_name, u.email AS reporter_email "
            "FROM reports r "
            "JOIN opportunities o ON o.opportunity_id = r.opportunity_id "
            "JOIN employer_profiles ep ON ep.employer_profile_id = o.employer_profile_id "
            "JOIN users u ON u.user_id = r.reporter_user_id "
            "WHERE r.report_id = %s",
            (report_id,),
        )
        if row is None:
            return None
        return {
            "report": Report(
                report_id=row["report_id"],
                reporter_user_id=row["reporter_user_id"],
                opportunity_id=row["report_opportunity_id"],
                reason=row["reason"],
                description=row.get("description"),
                status=row["report_status"],
                created_at=row.get("report_created_at"),
                resolved_at=row.get("report_resolved_at"),
            ),
            "opportunity": Opportunity(**{
                col: row[f"opp_{col}"] for col in OPPORTUNITY_COLUMNS
            }),
            "organization": {
                "employer_profile_id": row["ep_id"],
                "user_id": row["employer_user_id"],
                "organization_name": row["organization_name"],
                "industry": row.get("employer_industry"),
                "location": row.get("employer_location"),
            },
            "reporter": {
                "user_id": row["reporter_user_id"],
                "full_name": row["reporter_name"],
                "email": row["reporter_email"],
            },
        }

    @staticmethod
    def _check_status(status: str) -> None:
        if status not in RESOLVED_STATUSES:
            raise ValueError(f"Invalid resolved report status: {status}")

    def resolve(
        self, report_id: int, status: str, *, commit: bool = True
    ) -> int:
        self._check_status(status)
        result = self._execute(
            "UPDATE reports SET status = %s, resolved_at = NOW() "
            "WHERE report_id = %s AND status = 'open'",
            (status, report_id),
            commit=commit,
        )
        return result.rowcount

    def resolve_open_for_opportunity(
        self,
        opportunity_id: int,
        status: str = "actioned",
        *,
        exclude_report_id: int | None = None,
        commit: bool = True,
    ) -> int:
        self._check_status(status)
        sql = (
            "UPDATE reports SET status = %s, resolved_at = NOW() "
            "WHERE opportunity_id = %s AND status = 'open'"
        )
        params: list[Any] = [status, opportunity_id]
        # Only a placeholder count is formatted - never user input.
        if exclude_report_id is not None:
            sql += " AND report_id <> %s"
            params.append(exclude_report_id)
        result = self._execute(sql, params, commit=commit)
        return result.rowcount
