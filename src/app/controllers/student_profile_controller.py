"""StudentProfileController – FR-04 Manage Student Profile.

Views: StudentDashboardView (student/dashboard.html), StudentProfileView (student/profile.html).
Model: StudentProfile (and User for the full name).
"""
from datetime import datetime

from flask import Blueprint, flash, redirect, render_template, request, session, url_for

from ..models.student_profile import StudentProfile
from ..models.user import User
from ..services.auth_service import role_required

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
    profile = StudentProfile.get_or_create(session["user_id"])
    strength, strength_hint = profile.strength(session.get("full_name"))
    first_name = (session.get("full_name") or "").split(" ")[0]

    # TODO (Wednesday integration with Menna): real counts and recent applications
    # from her Application model (FR-20).
    active_applications = 0
    recent_applications = []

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
    """FR-04: view the saved profile."""
    profile = StudentProfile.get_or_create(session["user_id"])
    form = {
        "full_name": session.get("full_name", ""),
        "university": profile.university or "",
        "program": profile.program or "",
        "graduation_year": str(profile.graduation_year or ""),
        "skills": profile.skills or "",
        "interests": profile.interests or "",
        "experience_summary": profile.experience_summary or "",
    }
    return render_template("student/profile.html", form=form, errors={}, profile=profile)


@student_bp.route("/profile", methods=["POST"])
@role_required("student")
def save_profile():
    """FR-04: create or edit the profile. Invalid input -> errors shown, nothing saved."""
    profile = StudentProfile.get_or_create(session["user_id"])
    form = {field: request.form.get(field, "").strip() for field in PROFILE_FIELDS}

    errors = StudentProfile.validate(form)
    if errors:
        flash("Please fix the highlighted fields. Nothing was saved.", "error")
        return render_template("student/profile.html", form=form, errors=errors,
                               profile=profile), 400

    profile.university = form["university"]
    profile.program = form["program"]
    profile.graduation_year = int(form["graduation_year"])
    profile.skills = form["skills"] or None
    profile.interests = form["interests"] or None
    profile.experience_summary = form["experience_summary"] or None
    profile.save()

    if form["full_name"] != session.get("full_name"):
        User.update_full_name(session["user_id"], form["full_name"])
        session["full_name"] = form["full_name"]

    flash("Your profile was saved.", "success")
    return redirect(url_for("student.show_profile"))
