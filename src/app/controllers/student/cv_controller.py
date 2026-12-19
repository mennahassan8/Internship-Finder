import os

from flask import (Blueprint, abort, current_app, flash, redirect,
                   render_template, request, send_file, session, url_for)

from ...models.cv import CV
from ...models.student_profile import StudentProfile
from ...repositories.cv_repository import CVRepository
from ...services.auth_service import is_safe_next, login_required, role_required

cv_bp = Blueprint("cv", __name__, url_prefix="/student/cv")


def _redirect_target(default_endpoint="cv.upload_cv"):
    next_url = request.form.get("next", "").strip()
    if is_safe_next(next_url):
        return redirect(next_url)
    return redirect(url_for(default_endpoint))


def _save_or_replace_cv(is_replace=False):
    profile = StudentProfile.get_or_create(session["user_id"])
    cv_repository = CVRepository()
    active_cv = cv_repository.get_active(profile.student_profile_id)
    file_storage = request.files.get("cv_file")

    is_valid, error, file_bytes, safe_name = CV.validate(
        file_storage,
        max_bytes=current_app.config.get("MAX_CV_BYTES", 5 * 1024 * 1024),
    )
    if not is_valid:
        flash(error, "error")
        return render_template(
            "cv/manage.html",
            profile=profile,
            active_cv=active_cv,
            cv_error=error,
        ), 400

    upload_root = current_app.config["UPLOAD_FOLDER"]
    if is_replace and active_cv is not None:
        cv_repository.replace(profile.student_profile_id, safe_name, file_bytes, upload_root)
        flash("Your CV was replaced.", "success")
    else:
        cv_repository.store(profile.student_profile_id, safe_name, file_bytes, upload_root)
        flash("Your CV was uploaded.", "success")

    return _redirect_target()


@cv_bp.route("", methods=["GET", "POST"])
@role_required("student")
def upload_cv():
    if request.method == "POST":
        return _save_or_replace_cv(is_replace=False)

    profile = StudentProfile.get_or_create(session["user_id"])
    active_cv = CVRepository().get_active(profile.student_profile_id)
    return render_template(
        "cv/manage.html",
        profile=profile,
        active_cv=active_cv,
        cv_error=None,
    )


@cv_bp.route("/replace", methods=["POST"])
@role_required("student")
def replace_cv():
    return _save_or_replace_cv(is_replace=True)


@cv_bp.route("/remove", methods=["POST"])
@role_required("student")
def remove_cv():
    profile = StudentProfile.get_or_create(session["user_id"])
    removed = CVRepository().remove_active(profile.student_profile_id)
    if removed:
        flash(
            "Your active CV was removed. Previously submitted applications keep their CV.",
            "success",
        )
    else:
        flash("You do not have an active CV to remove.", "error")
    return _redirect_target()


@cv_bp.route("/<int:cv_id>/download", methods=["GET"])
@login_required
def download_cv(cv_id):
    cv_repository = CVRepository()
    cv = cv_repository.get_by_id(cv_id)
    if cv is None:
        abort(404)

    role = session.get("role")
    if role == "student":
        profile = StudentProfile.get_or_create(session["user_id"])
        if cv.student_profile_id != profile.student_profile_id:
            abort(403)
    elif role == "employer":
        if not cv_repository.is_accessible_by_employer(cv_id, session["user_id"]):
            abort(403)
    else:
        abort(403)

    disk_path = cv.resolve_disk_path(current_app.config["UPLOAD_FOLDER"])
    if not disk_path or not os.path.isfile(disk_path):
        abort(404)

    response = send_file(
        disk_path,
        mimetype="application/pdf",
        as_attachment=False,
        download_name=cv.file_name,
    )
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response
