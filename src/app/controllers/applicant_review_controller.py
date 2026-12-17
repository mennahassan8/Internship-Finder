from flask import (Blueprint, abort, flash, redirect, render_template,
                   request, session, url_for)

from ..models.application import ALLOWED_TRANSITIONS, STATUSES, Application
from ..models.application_status_history import STATUS_LABELS
from ..models.employer_profile import EmployerProfile
from ..models.opportunity import Opportunity
from ..services.auth_service import role_required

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

    applicants = Application.list_by_opportunity(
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

    record = Application.find_detail_for_employer(application_id, profile.employer_profile_id)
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
