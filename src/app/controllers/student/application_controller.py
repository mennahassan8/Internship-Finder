import pymysql
from flask import (Blueprint, abort, current_app, flash, redirect, render_template,
                   request, session, url_for)

from ...models.application import (
    Application,
    ApplicationWithdrawalError,
    DuplicateApplicationError,
)
from ...models.opportunity import Opportunity
from ...models.student_profile import StudentProfile
from ...repositories.application_repository import ApplicationRepository
from ...repositories.cv_repository import CVRepository
from ...repositories.employer_profile_repository import EmployerProfileRepository
from ...services.auth_service import current_user, role_required
from ...services.notification_service import notify

application_bp = Blueprint("application", __name__)


def _apply_context(opp, org, profile, active_cv, existing=None,
                   cover_message="", confirm_eligibility=False, errors=None):
    user = current_user()
    full_name = user.full_name if user else session.get("full_name", "")
    profile_complete = bool(
        (full_name or "").strip()
        and (profile.university or "").strip()
        and (profile.program or "").strip()
        and profile.graduation_year
    )
    return {
        "opportunity": opp,
        "organization": org,
        "profile": profile,
        "full_name": full_name,
        "profile_complete": profile_complete,
        "active_cv": active_cv,
        "existing": existing,
        "cover_message": cover_message,
        "confirm_eligibility": confirm_eligibility,
        "errors": errors or {},
    }


def _notify_employer_of_application(opp, student_name):
    employer = EmployerProfileRepository().get_by_id(opp.employer_profile_id)
    if employer is None or not employer.user_id:
        return
    try:
        notify(
            employer.user_id,
            "application_submitted",
            f"{student_name or 'A student'} applied to {opp.title}.",
        )
    except (ValueError, pymysql.MySQLError):
        current_app.logger.exception("Could not notify the employer about a new application")


def _handle_apply_submission(opportunity_id):
    bundle = Opportunity.find_public(opportunity_id)
    if bundle is None:
        abort(404)

    opp = bundle["opportunity"]
    org = bundle["organization"]
    profile = StudentProfile.get_or_create(session["user_id"])
    active_cv = CVRepository().get_active(profile.student_profile_id)
    application_repository = ApplicationRepository()
    existing = application_repository.find_by_student_and_opportunity(
        profile.student_profile_id, opp.opportunity_id
    )
    user = current_user()
    full_name = user.full_name if user else session.get("full_name", "")

    cover_message = request.form.get("cover_message", "").strip()
    confirm_eligibility = request.form.get("confirm_eligibility") == "on"

    errors = Application.validate_submission(
        opp, profile, active_cv, cover_message, confirm_eligibility, full_name,
        already_applied=existing is not None,
    )
    if errors:
        flash(next(iter(errors.values())), "error")
        ctx = _apply_context(
            opp, org, profile, active_cv,
            existing=existing,
            cover_message=cover_message,
            confirm_eligibility=confirm_eligibility,
            errors=errors,
        )
        return render_template("applications/apply.html", **ctx), 400

    try:
        application_id = application_repository.create(
            student_profile_id=profile.student_profile_id,
            opportunity_id=opp.opportunity_id,
            cv_id=active_cv.cv_id,
            cover_message=cover_message,
            user_id=session["user_id"],
        )
    except DuplicateApplicationError as exc:
        flash(str(exc), "error")
        existing = application_repository.find_by_student_and_opportunity(
            profile.student_profile_id, opp.opportunity_id
        )
        ctx = _apply_context(
            opp, org, profile, active_cv,
            existing=existing,
            cover_message=cover_message,
            confirm_eligibility=confirm_eligibility,
            errors={"duplicate": str(exc)},
        )
        return render_template("applications/apply.html", **ctx), 400

    _notify_employer_of_application(opp, full_name)
    flash("Your application was submitted.", "success")
    return redirect(url_for("application.detail", application_id=application_id))


@application_bp.route("/student/applications", methods=["GET"])
@role_required("student")
def history():
    profile = StudentProfile.get_or_create(session["user_id"])
    applications = ApplicationRepository().list_by_student(profile.student_profile_id)
    return render_template("applications/history.html", applications=applications)


@application_bp.route("/student/applications/<int:application_id>", methods=["GET"])
@role_required("student")
def detail(application_id):
    profile = StudentProfile.get_or_create(session["user_id"])
    record = ApplicationRepository().find_detail_for_student(
        application_id, profile.student_profile_id
    )
    if record is None:
        abort(404)
    return render_template("applications/detail.html", **record)


@application_bp.route("/student/applications/opportunities", methods=["GET"])
@role_required("student")
def browse_open():
    profile = StudentProfile.get_or_create(session["user_id"])
    listings = Opportunity.list_published()
    applied_ids = ApplicationRepository().applied_opportunity_ids(
        profile.student_profile_id
    )
    return render_template(
        "applications/browse.html",
        listings=listings,
        applied_ids=applied_ids,
    )


@application_bp.route("/student/applications/apply/<int:opportunity_id>", methods=["GET", "POST"])
@role_required("student")
def apply(opportunity_id):
    if request.method == "POST":
        return _handle_apply_submission(opportunity_id)

    bundle = Opportunity.find_public(opportunity_id)
    if bundle is None:
        abort(404)

    opp = bundle["opportunity"]
    org = bundle["organization"]
    profile = StudentProfile.get_or_create(session["user_id"])
    active_cv = CVRepository().get_active(profile.student_profile_id)
    existing = ApplicationRepository().find_by_student_and_opportunity(
        profile.student_profile_id, opp.opportunity_id
    )
    ctx = _apply_context(opp, org, profile, active_cv, existing=existing)
    return render_template("applications/apply.html", **ctx)


@application_bp.route("/applications", methods=["POST"])
@role_required("student")
def submit_application():
    opportunity_id = request.form.get("opportunity_id", type=int)
    if not opportunity_id:
        abort(400)
    return _handle_apply_submission(opportunity_id)


@application_bp.route(
    "/student/applications/<int:application_id>/withdraw", methods=["POST"]
)
@role_required("student")
def withdraw(application_id):
    profile = StudentProfile.get_or_create(session["user_id"])
    try:
        withdrawn = ApplicationRepository().withdraw(
            application_id, profile.student_profile_id, session["user_id"]
        )
    except ApplicationWithdrawalError as exc:
        flash(str(exc), "error")
        return redirect(url_for("application.detail", application_id=application_id))

    if not withdrawn:
        abort(404)

    flash("Your application was withdrawn.", "success")
    return redirect(url_for("application.detail", application_id=application_id))
