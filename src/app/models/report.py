from datetime import datetime

from ..db import get_db
from ..utils.constants import REPORT_REASONS
from .opportunity import OPPORTUNITY_COLUMNS, Opportunity

STATUSES = ("open", "dismissed", "actioned")
STATUS_LABELS = {
    "open": "Open",
    "dismissed": "Dismissed",
    "actioned": "Actioned",
}
STATUS_BADGES = {
    "open": "badge-submitted",
    "dismissed": "badge-neutral",
    "actioned": "badge-rejected",
}
REASON_LABELS = {
    "suspicious_scam": "Suspicious or scam",
    "misleading_information": "Misleading information",
    "inappropriate_content": "Inappropriate content",
    "discriminatory": "Discriminatory",
    "other": "Other",
}
REASONS = tuple(REPORT_REASONS)


def _format_dt(value):
    if not value:
        return "Recently"
    if isinstance(value, datetime):
        return value.strftime("%d %b %Y, %H:%M")
    return str(value)


class Report:
    """User-submitted concern about a public opportunity listing (FR-27/28)."""

    def __init__(self, report_id, reporter_user_id, opportunity_id, reason,
                 description=None, status="open", created_at=None, resolved_at=None):
        self.report_id = report_id
        self.reporter_user_id = reporter_user_id
        self.opportunity_id = opportunity_id
        self.reason = reason
        self.description = description
        self.status = status
        self.created_at = created_at
        self.resolved_at = resolved_at

    def reason_label(self):
        return REASON_LABELS.get(self.reason, (self.reason or "other").replace("_", " ").title())

    def status_label(self):
        return STATUS_LABELS.get(self.status, (self.status or "open").title())

    def status_badge_class(self):
        return STATUS_BADGES.get(self.status, "badge-neutral")

    def is_open(self):
        return self.status == "open"

    def created_display(self):
        return _format_dt(self.created_at)

    def resolved_display(self):
        return _format_dt(self.resolved_at) if self.resolved_at else ""

    @staticmethod
    def create(reporter_user_id, opportunity_id, reason, description=None,
               *, db=None, commit=True):
        if reason not in REASON_LABELS:
            raise ValueError(f"Unknown report reason: {reason}")
        conn = db or get_db()
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO reports (reporter_user_id, opportunity_id, reason, description, status) "
                "VALUES (%s, %s, %s, %s, 'open')",
                (reporter_user_id, opportunity_id, reason, description or None),
            )
            report_id = cur.lastrowid
        if commit:
            conn.commit()
        return report_id

    @staticmethod
    def find_by_id(report_id):
        db = get_db()
        with db.cursor() as cur:
            cur.execute("SELECT * FROM reports WHERE report_id = %s", (report_id,))
            row = cur.fetchone()
        return Report(**row) if row else None

    @staticmethod
    def has_open_report(reporter_user_id, opportunity_id):
        db = get_db()
        with db.cursor() as cur:
            cur.execute(
                "SELECT 1 FROM reports "
                "WHERE reporter_user_id = %s AND opportunity_id = %s AND status = 'open' "
                "LIMIT 1",
                (reporter_user_id, opportunity_id),
            )
            return cur.fetchone() is not None

    @staticmethod
    def list_open():
        db = get_db()
        with db.cursor() as cur:
            cur.execute(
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
            rows = cur.fetchall()
        results = []
        for row in rows:
            results.append({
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
            })
        return results

    @staticmethod
    def find_detail(report_id):
        db = get_db()
        with db.cursor() as cur:
            cur.execute(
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
            row = cur.fetchone()
        if not row:
            return None
        report = Report(
            report_id=row["report_id"],
            reporter_user_id=row["reporter_user_id"],
            opportunity_id=row["report_opportunity_id"],
            reason=row["reason"],
            description=row.get("description"),
            status=row["report_status"],
            created_at=row.get("report_created_at"),
            resolved_at=row.get("report_resolved_at"),
        )
        opportunity = Opportunity(**{
            col: row[f"opp_{col}"] for col in OPPORTUNITY_COLUMNS
        })
        return {
            "report": report,
            "opportunity": opportunity,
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
    def resolve(report_id, status, *, db=None, commit=True):
        if status not in ("dismissed", "actioned"):
            raise ValueError(f"Invalid resolved report status: {status}")
        conn = db or get_db()
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE reports SET status = %s, resolved_at = NOW() "
                "WHERE report_id = %s AND status = 'open'",
                (status, report_id),
            )
            changed = cur.rowcount
        if commit:
            conn.commit()
        return changed

    @staticmethod
    def resolve_open_for_opportunity(opportunity_id, status="actioned",
                                     *, exclude_report_id=None, db=None, commit=True):
        if status not in ("dismissed", "actioned"):
            raise ValueError(f"Invalid resolved report status: {status}")
        conn = db or get_db()
        sql = (
            "UPDATE reports SET status = %s, resolved_at = NOW() "
            "WHERE opportunity_id = %s AND status = 'open'"
        )
        params = [status, opportunity_id]
        if exclude_report_id is not None:
            sql += " AND report_id <> %s"
            params.append(exclude_report_id)
        with conn.cursor() as cur:
            cur.execute(sql, params)
            changed = cur.rowcount
        if commit:
            conn.commit()
        return changed
