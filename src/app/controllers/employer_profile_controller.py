from flask import Blueprint, flash, redirect, render_template, request, session, url_for

from ..models.employer_profile import SIZE_OPTIONS, EmployerProfile
from ..services.auth_service import role_required

employer_profile_bp = Blueprint("employer_profile", __name__, url_prefix="/employer")

PROFILE_FIELDS = ("organization_name", "description", "industry", "location",
                  "contact_email", "contact_phone", "website",
                  "organization_size")


def _profile_form(profile):
    return {
        field: (getattr(profile, field) if profile else "") or ""
        for field in PROFILE_FIELDS
    }


def _profile_kwargs(form):
    return {
        "description": form["description"] or None,
        "industry": form["industry"] or None,
        "location": form["location"] or None,
        "contact_email": form["contact_email"] or None,
        "contact_phone": form["contact_phone"] or None,
        "website": form["website"] or None,
        "organization_size": form["organization_size"] or None,
    }


@employer_profile_bp.route("/profile", methods=["GET"])
@role_required("employer")
def show_profile():
    profile = EmployerProfile.find_by_user_id(session["user_id"])
    return render_template(
        "employer/profile.html",
        form=_profile_form(profile),
        errors={},
        profile=profile,
        size_options=SIZE_OPTIONS,
    )


@employer_profile_bp.route("/profile", methods=["POST"])
@role_required("employer")
def save_profile():
    form = {field: request.form.get(field, "").strip() for field in PROFILE_FIELDS}
    errors = EmployerProfile.validate(form)
    profile = EmployerProfile.find_by_user_id(session["user_id"])

    if errors:
        flash("Please fix the highlighted fields. Nothing was saved.", "error")
        return render_template(
            "employer/profile.html",
            form=form,
            errors=errors,
            profile=profile,
            size_options=SIZE_OPTIONS,
        ), 400

    if profile is None:
        EmployerProfile.create(
            session["user_id"],
            form["organization_name"],
            **_profile_kwargs(form),
        )
        flash("Organization profile saved. It is pending approval.", "success")
    else:
        EmployerProfile.update(
            session["user_id"],
            form["organization_name"],
            **_profile_kwargs(form),
        )
        flash("Organization profile saved.", "success")

    return redirect(url_for("employer_profile.show_profile"))
