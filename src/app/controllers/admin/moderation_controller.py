from flask import (Blueprint, abort, flash, redirect, render_template, request,
                   session, url_for)

from ...models.moderation_action import ACTION_LABELS
from ...repositories.moderation_action_repository import ModerationActionRepository
from ...repositories.report_repository import ReportRepository
from ...services.auth_service import role_required
from ...services.moderation_service import (
    ReportAlreadyResolvedError,
    ReportNotFoundError,
    dismiss_report as service_dismiss_report,
    hide_reported_listing as service_hide_listing,
)
from ...utils.constants import ADMIN_NOTE_MAX
from ...utils.validators import validate_admin_note

moderation_bp = Blueprint("moderation", __name__, url_prefix="/admin/reports")


def _render_detail(detail, note="", errors=None, status_code=200):
    return render_template(
        "admin/report_detail.html",
        report=detail["report"],
        opp=detail["opportunity"],
        organization=detail["organization"],
        reporter=detail["reporter"],
        note=note,
        errors=errors or {},
        note_max=ADMIN_NOTE_MAX,
    ), status_code


@moderation_bp.route("", methods=["GET"])
@role_required("admin")
def queue():
    open_reports = ReportRepository().list_open()
    history = ModerationActionRepository().list_recent(("hide_listing", "dismiss_report"))
    return render_template(
        "admin/moderation_queue.html",
        open_reports=open_reports,
        history=history,
        labels=ACTION_LABELS,
    )


@moderation_bp.route("/<int:report_id>", methods=["GET"])
@role_required("admin")
def detail(report_id):
    record = ReportRepository().find_detail(report_id)
    if record is None:
        abort(404)
    return _render_detail(record)


@moderation_bp.route("/<int:report_id>/hide", methods=["POST"])
@role_required("admin")
def hide_listing(report_id):
    record = ReportRepository().find_detail(report_id)
    if record is None:
        abort(404)

    raw_note = request.form.get("note", "")
    cleaned_note, err = validate_admin_note(raw_note)
    if err:
        flash(err, "error")
        return _render_detail(record, note=cleaned_note, errors={"note": err}, status_code=400)

    try:
        service_hide_listing(report_id, session["user_id"], cleaned_note)
    except ReportNotFoundError:
        abort(404)
    except ReportAlreadyResolvedError as exc:
        flash(str(exc), "error")
        return redirect(url_for("moderation.queue"))

    flash("Listing hidden and employer notified.", "success")
    return redirect(url_for("moderation.queue"))


@moderation_bp.route("/<int:report_id>/dismiss", methods=["POST"])
@role_required("admin")
def dismiss_report(report_id):
    record = ReportRepository().find_detail(report_id)
    if record is None:
        abort(404)

    raw_note = request.form.get("note", "")
    cleaned_note, err = validate_admin_note(raw_note)
    if err:
        flash(err, "error")
        return _render_detail(record, note=cleaned_note, errors={"note": err}, status_code=400)

    try:
        service_dismiss_report(report_id, session["user_id"], cleaned_note)
    except ReportNotFoundError:
        abort(404)
    except ReportAlreadyResolvedError as exc:
        flash(str(exc), "error")
        return redirect(url_for("moderation.queue"))

    flash("Report dismissed. Listing remains visible.", "success")
    return redirect(url_for("moderation.queue"))
