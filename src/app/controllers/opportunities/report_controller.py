from flask import (Blueprint, abort, flash, redirect, render_template, request,
                   session, url_for)

from ...models.report import REASON_LABELS, REASONS
from ...repositories.employer_profile_repository import EmployerProfileRepository
from ...repositories.opportunity_repository import OpportunityRepository
from ...repositories.report_repository import ReportRepository
from ...services.auth_service import login_required
from ...utils.constants import REPORT_DESC_MAX, REPORT_DESC_MIN
from ...utils.validators import validate_report

report_bp = Blueprint("report", __name__)


def _is_listing_owner(user_id, opp, organization):
    owner_user_id = organization.get("user_id")
    if owner_user_id is not None:
        return owner_user_id == user_id
    if session.get("role") == "employer":
        profile = EmployerProfileRepository().get_by_user_id(user_id)
        return profile is not None and profile.employer_profile_id == opp.employer_profile_id
    return False


def _render_report_form(opp, organization, form=None, errors=None, status_code=200):
    return render_template(
        "opportunities/report.html",
        opp=opp,
        organization=organization,
        reasons=REASONS,
        reason_labels=REASON_LABELS,
        form=form or {"reason": "", "description": ""},
        errors=errors or {},
        desc_min=REPORT_DESC_MIN,
        desc_max=REPORT_DESC_MAX,
    ), status_code


@report_bp.route("/opportunities/<int:opportunity_id>/report", methods=["GET", "POST"])
@login_required
def report_form(opportunity_id):
    bundle = OpportunityRepository().find_public(opportunity_id)
    if bundle is None:
        abort(404)

    opp = bundle["opportunity"]
    organization = bundle["organization"]
    user_id = session["user_id"]

    if _is_listing_owner(user_id, opp, organization):
        flash("You cannot report your own listing.", "error")
        return redirect(url_for("search.detail", opp_id=opportunity_id))

    if ReportRepository().has_open_report(user_id, opportunity_id):
        flash("You already have an open report for this listing.", "error")
        return redirect(url_for("search.detail", opp_id=opportunity_id))

    if request.method == "GET":
        return _render_report_form(opp, organization)

    raw = {
        "reason": request.form.get("reason", ""),
        "description": request.form.get("description", ""),
    }
    cleaned, errors = validate_report(raw)
    if errors:
        flash("Please fix the highlighted fields. Nothing was submitted.", "error")
        return _render_report_form(
            opp, organization, form=cleaned, errors=errors, status_code=400
        )

    ReportRepository().create(
        reporter_user_id=user_id,
        opportunity_id=opportunity_id,
        reason=cleaned["reason"],
        description=cleaned["description"] or None,
    )
    flash("Thank you. Your report has been submitted for administrator review.", "success")
    return redirect(url_for("search.detail", opp_id=opportunity_id))
