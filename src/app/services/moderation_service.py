"""Transactional moderation operations.

The service owns the transaction: repositories are called with ``commit=False``
and share one connection. This module deliberately does NOT import ``get_db``
or open cursors - storage belongs to the repository layer.
"""

from ..repositories.base_repository import BaseRepository
from ..repositories.moderation_action_repository import ModerationActionRepository
from ..repositories.opportunity_repository import OpportunityRepository
from ..repositories.report_repository import ReportRepository
from ..services.notification_service import notify
from ..utils.validators import validate_admin_note


class ReportNotFoundError(LookupError):
    """Raised when the target report does not exist."""


class ReportAlreadyResolvedError(ValueError):
    """Raised when an administrator tries to act on a non-open report."""


def _repositories(db=None):
    """Resolve one connection and bind every repository to it."""
    connection = BaseRepository(db).db
    return connection, (
        ReportRepository(connection),
        OpportunityRepository(connection),
        ModerationActionRepository(connection),
    )


def _validated_note(action_note):
    cleaned_note, err = validate_admin_note(action_note)
    if err:
        raise ValueError(err)
    return cleaned_note or None


def _open_report_detail(report_repo, report_id):
    detail = report_repo.find_detail(report_id)
    if detail is None:
        raise ReportNotFoundError("Report not found.")
    if not detail["report"].is_open():
        raise ReportAlreadyResolvedError("This report has already been resolved.")
    return detail


def hide_reported_listing(report_id, admin_id, action_note="", *, db=None):
    """Atomically hide a listing, resolve reports, log audit, and notify."""
    connection, (report_repo, opportunity_repo, moderation_repo) = _repositories(db)
    detail = _open_report_detail(report_repo, report_id)
    note_value = _validated_note(action_note)

    opp = detail["opportunity"]
    employer_user_id = detail["organization"]["user_id"]
    message = f"Your listing '{opp.title}' was hidden by an administrator after a report."

    try:
        changed = report_repo.resolve(report_id, "actioned", commit=False)
        if changed == 0:
            raise ReportAlreadyResolvedError("This report has already been resolved.")
        report_repo.resolve_open_for_opportunity(
            opp.opportunity_id, "actioned",
            exclude_report_id=report_id, commit=False,
        )
        opportunity_repo.set_status(opp, "hidden", commit=False)
        moderation_repo.record(
            admin_id, "hide_listing", opportunity_id=opp.opportunity_id,
            report_id=report_id, action_note=note_value, commit=False,
        )
        notify(employer_user_id, "listing_hidden", message,
               db=connection, commit=False)
        report_repo.commit()
    except Exception:
        report_repo.rollback()
        raise


def dismiss_report(report_id, admin_id, action_note="", *, db=None):
    """Atomically dismiss an open report and record the moderation audit action."""
    connection, (report_repo, opportunity_repo, moderation_repo) = _repositories(db)
    detail = _open_report_detail(report_repo, report_id)
    note_value = _validated_note(action_note)

    opp = detail["opportunity"]
    try:
        changed = report_repo.resolve(report_id, "dismissed", commit=False)
        if changed == 0:
            raise ReportAlreadyResolvedError("This report has already been resolved.")
        moderation_repo.record(
            admin_id, "dismiss_report", opportunity_id=opp.opportunity_id,
            report_id=report_id, action_note=note_value, commit=False,
        )
        report_repo.commit()
    except Exception:
        report_repo.rollback()
        raise
