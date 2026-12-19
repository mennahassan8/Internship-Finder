from datetime import datetime

from flask import Blueprint, flash, redirect, render_template, request, session, url_for

from ...models.student_profile import StudentProfile
from ...repositories.application_repository import ApplicationRepository
from ...repositories.cv_repository import CVRepository
from ...repositories.student_profile_repository import StudentProfileRepository
from ...repositories.user_repository import UserRepository
from ...services.auth_service import role_required

student_bp = Blueprint("student", __name__, url_prefix="/student")

PROFILE_FIELDS = ("full_name", "university", "program", "graduation_year",
                  "skills", "interests", "experience_summary")


def _greeting():
    hour = datetime.now().hour
    if hour < 12:
        return "Good morning"
    if hour < 18:
        return "Good afternoon"
    return "Good evening"


@student_bp.route("/dashboard")
@role_required("student")
def dashboard():
    profile = StudentProfileRepository().get_or_create(session["user_id"])
    strength, strength_hint = profile.strength(session.get("full_name"))
    first_name = (session.get("full_name") or "").split(" ")[0]

    active_applications, recent_applications = ApplicationRepository().recent_for_dashboard(
        profile.student_profile_id
    )

    return render_template(
        "student/dashboard.html",
        greeting=_greeting(), first_name=first_name,
        strength=strength, strength_hint=strength_hint,
        active_applications=active_applications,
        recent_applications=recent_applications,
    )


@student_bp.route("/profile", methods=["GET"])
@role_required("student")
def show_profile():
    profile = StudentProfileRepository().get_or_create(session["user_id"])
    active_cv = CVRepository().get_active(profile.student_profile_id)
    form = {
        "full_name": session.get("full_name", ""),
        "university": profile.university or "",
        "program": profile.program or "",
        "graduation_year": str(profile.graduation_year or ""),
        "skills": profile.skills or "",
        "interests": profile.interests or "",
        "experience_summary": profile.experience_summary or "",
    }
    return render_template(
        "student/profile.html",
        form=form,
        errors={},
        profile=profile,
        active_cv=active_cv,
    )


@student_bp.route("/profile", methods=["POST"])
@role_required("student")
def save_profile():
    profile = StudentProfileRepository().get_or_create(session["user_id"])
    active_cv = CVRepository().get_active(profile.student_profile_id)
    cleaned, errors = StudentProfile.clean(request.form)
    if errors:
        form = {field: request.form.get(field, "").strip() for field in PROFILE_FIELDS}
        flash("Please fix the highlighted fields. Nothing was saved.", "error")
        return render_template(
            "student/profile.html",
            form=form,
            errors=errors,
            profile=profile,
            active_cv=active_cv,
        ), 400

    profile.university = cleaned["university"]
    profile.program = cleaned["program"]
    profile.graduation_year = cleaned["graduation_year"]
    profile.skills = cleaned["skills"] or None
    profile.interests = cleaned["interests"] or None
    profile.experience_summary = cleaned["experience_summary"] or None
    StudentProfileRepository().update(profile)

    if cleaned["full_name"] != session.get("full_name"):
        UserRepository().update_full_name(session["user_id"], cleaned["full_name"])
        session["full_name"] = cleaned["full_name"]

    flash("Your profile was saved.", "success")
    return redirect(url_for("student.show_profile"))
