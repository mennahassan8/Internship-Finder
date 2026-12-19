from flask import (Blueprint, abort, flash, redirect, render_template,
                   request, session, url_for)

from ...models.application import ALLOWED_TRANSITIONS, STATUSES, Application
from ...models.application_status_history import STATUS_LABELS
from ...models.employer_profile import EmployerProfile
from ...models.opportunity import Opportunity
from ...repositories.application_repository import ApplicationRepository
from ...services.auth_service import role_required
from ...services.notification_service import notify

applicant_review_bp = Blueprint("applicant_review", __name__)


def _profile_or_redirect():
    profile = EmployerProfile.find_by_user_id(session["user_id"])
    if profile is None:
        flash("Create your organization profile before viewing applicants.", "error")
        return None
    return profile


@applicant_review_bp.route("/employer/listings/<int:opportunity_id>/applicants", methods=["GET"])
@role_required("employer")
def list_applicants(opportunity_id):
    profile = _profile_or_redirect()
    if profile is None:
        return redirect(url_for("employer_profile.show_profile"))

    listing = Opportunity.find_by_id(opportunity_id)
    if listing is None or listing.employer_profile_id != profile.employer_profile_id:
        abort(404)

    status_filter = request.args.get("status", "").strip().lower()
    if status_filter not in STATUSES:
        status_filter = ""

    sort = request.args.get("sort", "newest").strip().lower()
    if sort not in ("newest", "oldest"):
        sort = "newest"

    applicants = ApplicationRepository().list_by_opportunity(
        listing.opportunity_id,
        status=status_filter,
        sort=sort,
    )

    return render_template(
        "employer/applicants.html",
        profile=profile,
        listing=listing,
        applicants=applicants,
        status_filter=status_filter,
        sort=sort,
        statuses=STATUSES,
        status_labels=STATUS_LABELS,
    )


@applicant_review_bp.route("/employer/applications/<int:application_id>", methods=["GET"])
@role_required("employer")
def applicant_detail(application_id):
    profile = _profile_or_redirect()
    if profile is None:
        return redirect(url_for("employer_profile.show_profile"))

    record = ApplicationRepository().find_detail_for_employer(
        application_id, profile.employer_profile_id
    )
    if record is None:
        abort(404)

    allowed_next_statuses = ALLOWED_TRANSITIONS.get(
        record["application"].current_status, ()
    )

    return render_template(
        "employer/applicant_detail.html",
        profile=profile,
        status_labels=STATUS_LABELS,
        allowed_next_statuses=allowed_next_statuses,
        **record,
    )


@applicant_review_bp.route("/employer/applications/<int:application_id>/status", methods=["POST"])
@role_required("employer")
def update_status(application_id):
    profile = _profile_or_redirect()
    if profile is None:
        return redirect(url_for("employer_profile.show_profile"))

    record = ApplicationRepository().find_detail_for_employer(
        application_id, profile.employer_profile_id
    )
    if record is None:
        abort(404)

    application = record["application"]
    opportunity = record["opportunity"]
    allowed_next_statuses = ALLOWED_TRANSITIONS.get(application.current_status, ())

    new_status = request.form.get("new_status", "").strip().lower()
    change_note = request.form.get("change_note", "").strip()

    error = None
    if len(change_note) > 255:
        error = "Status note must be at most 255 characters."
    elif not Application.is_transition_allowed(application.current_status, new_status):
        error = (
            f"Cannot transition from {application.status_label()} "
            f"to {STATUS_LABELS.get(new_status, new_status or 'unknown')}."
        )

    if error:
        flash(error, "error")
        return render_template(
            "employer/applicant_detail.html",
            profile=profile,
            status_labels=STATUS_LABELS,
            allowed_next_statuses=allowed_next_statuses,
            status_error=error,
            **record,
        ), 400

    ApplicationRepository().change_status(
        application_id=application.application_id,
        new_status=new_status,
        changed_by=session["user_id"],
        change_note=change_note or None,
    )

    student_user_id = record.get("student_user_id")
    if student_user_id:
        opp_title = opportunity.title if opportunity else "your application"
        label = STATUS_LABELS.get(new_status, new_status.replace("_", " ").title())
        notify(
            student_user_id,
            "application_status",
            f"Your application for {opp_title} is now {label}.",
        )

    flash(
        f"Application status updated to {STATUS_LABELS.get(new_status, new_status)}.",
        "success",
    )
    return redirect(url_for("applicant_review.applicant_detail", application_id=application_id))
