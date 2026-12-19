from flask import (Blueprint, abort, flash, redirect, render_template,
                   request, session, url_for)

from ...models.saved_opportunity import (DuplicateSavedOpportunityError,
                                         SavedOpportunity)
from ...models.student_profile import StudentProfile
from ...repositories.application_repository import ApplicationRepository
from ...repositories.opportunity_search_repository import OpportunitySearchRepository
from ...repositories.saved_opportunity_repository import SavedOpportunityRepository
from ...services.auth_service import is_safe_next, role_required

saved_opportunity_bp = Blueprint(
    "saved_opportunity", __name__, url_prefix="/student/saved"
)


def _redirect_target(default_endpoint="saved_opportunity.list_saved"):
    next_url = request.form.get("next", "").strip()
    if is_safe_next(next_url):
        return redirect(next_url)
    return redirect(url_for(default_endpoint))


def _render_save_error(opp, org, student_profile_id, message):
    flash(message, "error")
    saved_item = SavedOpportunityRepository.find_by_student_and_opportunity(
        student_profile_id, opp.opportunity_id
    )
    is_closed = opp.status != "published" or not opp.is_open()
    return render_template(
        "opportunities/detail.html",
        opp=opp,
        organization=org,
        is_closed=is_closed,
        saved_item=saved_item,
    ), 400


def _handle_save(opportunity_id):
    bundle = OpportunitySearchRepository.find_public(opportunity_id)
    if bundle is None:
        abort(404)

    opp = bundle["opportunity"]
    org = bundle["organization"]
    profile = StudentProfile.get_or_create(session["user_id"])

    error = SavedOpportunity.validate_save(opp, profile.student_profile_id)
    if error:
        return _render_save_error(opp, org, profile.student_profile_id, error)

    try:
        SavedOpportunityRepository.save(profile.student_profile_id, opp.opportunity_id)
    except DuplicateSavedOpportunityError as exc:
        return _render_save_error(opp, org, profile.student_profile_id, str(exc))

    flash("Opportunity saved.", "success")
    return _redirect_target()


@saved_opportunity_bp.route("", methods=["GET"])
@role_required("student")
def list_saved():
    profile = StudentProfile.get_or_create(session["user_id"])
    saved_items = SavedOpportunityRepository.list_by_student(profile.student_profile_id)
    applied_ids = ApplicationRepository().applied_opportunity_ids(
        profile.student_profile_id
    )
    return render_template(
        "saved/index.html",
        saved_items=saved_items,
        applied_ids=applied_ids,
    )


@saved_opportunity_bp.route("", methods=["POST"])
@role_required("student")
def save_from_form():
    opportunity_id = request.form.get("opportunity_id", type=int)
    if not opportunity_id:
        abort(400)
    return _handle_save(opportunity_id)


@saved_opportunity_bp.route("/<int:opportunity_id>", methods=["POST"])
@role_required("student")
def save(opportunity_id):
    return _handle_save(opportunity_id)


@saved_opportunity_bp.route("/<int:saved_opportunity_id>/remove", methods=["POST"])
@role_required("student")
def remove(saved_opportunity_id):
    profile = StudentProfile.get_or_create(session["user_id"])
    saved_item = SavedOpportunityRepository.find_by_id(saved_opportunity_id)
    if saved_item is None:
        abort(404)
    if saved_item.student_profile_id != profile.student_profile_id:
        abort(403)

    SavedOpportunityRepository.remove(saved_opportunity_id, profile.student_profile_id)
    flash("Opportunity removed from saved list.", "success")
    return _redirect_target()
