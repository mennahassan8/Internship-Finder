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


def _profile_kwargs(cleaned):
    # only known fields; empty optionals -> None
    return {
        "description": cleaned.get("description") or None,
        "industry": cleaned.get("industry") or None,
        "location": cleaned.get("location") or None,
        "contact_email": cleaned.get("contact_email") or None,
        "contact_phone": cleaned.get("contact_phone") or None,
        "website": cleaned.get("website") or None,
        "organization_size": cleaned.get("organization_size") or None,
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
    # Whitelist: only known fields are read; anything else is ignored.
    raw = {field: request.form.get(field, "") for field in PROFILE_FIELDS}
    cleaned, errors = EmployerProfile.clean(raw)
    profile = EmployerProfile.find_by_user_id(session["user_id"])

    # Keep entered (cleaned/normalized) values in the form on error.
    form = {field: (cleaned.get(field) or "") for field in PROFILE_FIELDS}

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
            cleaned["organization_name"],
            **_profile_kwargs(cleaned),
        )
        flash("Organization profile saved. It is pending approval.", "success")
    else:
        EmployerProfile.update(
            session["user_id"],
            cleaned["organization_name"],
            **_profile_kwargs(cleaned),
        )
        flash("Organization profile saved.", "success")

    return redirect(url_for("employer_profile.show_profile"))
