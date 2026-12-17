import inspect

from ..db import get_db
from ..models.moderation_action import ModerationAction
from ..models.report import Report
from ..services.notification_service import notify
from ..utils.validators import validate_admin_note


class ReportNotFoundError(LookupError):
    """Raised when the target report does not exist."""


class ReportAlreadyResolvedError(ValueError):
    """Raised when an administrator tries to act on a non-open report."""


def _accepts_kwarg(fn, name):
    try:
        sig = inspect.signature(fn)
    except (TypeError, ValueError):
        return False
    return any(
        p.kind == inspect.Parameter.VAR_KEYWORD or k == name
        for k, p in sig.parameters.items()
    )


def _call_in_tx(fn, *args, db, **kwargs):
    extra = {}
    if _accepts_kwarg(fn, "db"):
        extra["db"] = db
    if _accepts_kwarg(fn, "commit"):
        extra["commit"] = False
    return fn(*args, **kwargs, **extra)


def hide_reported_listing(report_id, admin_id, action_note=""):
    """Atomically hide a reported listing, resolve open reports, log audit, and notify."""
    detail = Report.find_detail(report_id)
    if detail is None:
        raise ReportNotFoundError("Report not found.")
    report = detail["report"]
    if not report.is_open():
        raise ReportAlreadyResolvedError("This report has already been resolved.")

    cleaned_note, err = validate_admin_note(action_note)
    if err:
        raise ValueError(err)
    note_value = cleaned_note or None

    opp = detail["opportunity"]
    employer_user_id = detail["organization"]["user_id"]
    message = f"Your listing '{opp.title}' was hidden by an administrator after a report."

    db = get_db()
    try:
        changed = _call_in_tx(Report.resolve, report_id, "actioned", db=db)
        if changed == 0:
            raise ReportAlreadyResolvedError("This report has already been resolved.")
        _call_in_tx(
            Report.resolve_open_for_opportunity,
            opp.opportunity_id,
            "actioned",
            exclude_report_id=report_id,
            db=db,
        )
        _call_in_tx(opp.set_status, "hidden", db=db)
        _call_in_tx(
            ModerationAction.record,
            admin_id,
            "hide_listing",
            opportunity_id=opp.opportunity_id,
            report_id=report_id,
            action_note=note_value,
            db=db,
        )
        _call_in_tx(
            notify,
            employer_user_id,
            "listing_hidden",
            message,
            db=db,
        )
        db.commit()
    except Exception:
        db.rollback()
        raise


def dismiss_report(report_id, admin_id, action_note=""):
    """Atomically dismiss an open report and record the moderation audit action."""
    detail = Report.find_detail(report_id)
    if detail is None:
        raise ReportNotFoundError("Report not found.")
    report = detail["report"]
    if not report.is_open():
        raise ReportAlreadyResolvedError("This report has already been resolved.")

    cleaned_note, err = validate_admin_note(action_note)
    if err:
        raise ValueError(err)
    note_value = cleaned_note or None

    opp = detail["opportunity"]
    db = get_db()
    try:
        changed = _call_in_tx(Report.resolve, report_id, "dismissed", db=db)
        if changed == 0:
            raise ReportAlreadyResolvedError("This report has already been resolved.")
        _call_in_tx(
            ModerationAction.record,
            admin_id,
            "dismiss_report",
            opportunity_id=opp.opportunity_id,
            report_id=report_id,
            action_note=note_value,
            db=db,
        )
        db.commit()
    except Exception:
        db.rollback()
        raise
