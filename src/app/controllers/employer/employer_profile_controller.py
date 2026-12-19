from flask import Blueprint, flash, redirect, render_template, request, session, url_for

from ...models.employer_profile import SIZE_OPTIONS, EmployerProfile
from ...repositories.employer_profile_repository import EmployerProfileRepository
from ...services.auth_service import role_required
from ...services.employer_dashboard_service import get_employer_dashboard_stats
from ...utils.constants import (
    COUNTRIES, INDUSTRY_OTHER, INDUSTRY_OPTIONS, ORGANIZATION_TYPES,
)

employer_profile_bp = Blueprint("employer_profile", __name__, url_prefix="/employer")

PROFILE_FIELDS = ("organization_name", "description", "industry", "industry_custom",
                  "city", "country", "organization_type", "contact_email",
                  "contact_phone", "website", "organization_size")

STORED_FIELDS = ("organization_name", "description", "industry", "location",
                 "city", "country", "organization_type", "contact_email",
                 "contact_phone", "website", "organization_size")


def _profile_form(profile):
    form = {
        field: (getattr(profile, field) if profile else "") or ""
        for field in STORED_FIELDS
    }
    industry = form.get("industry", "")
    if industry and industry not in INDUSTRY_OPTIONS:
        form["industry"] = INDUSTRY_OTHER
        form["industry_custom"] = industry
    else:
        form["industry_custom"] = ""
        form["industry"] = industry
    form["contact_email"] = (getattr(profile, "contact_email", "") if profile else "") or ""
    form["contact_phone"] = (getattr(profile, "contact_phone", "") if profile else "") or ""
    form["website"] = (getattr(profile, "website", "") if profile else "") or ""
    form["organization_size"] = (getattr(profile, "organization_size", "") if profile else "") or ""
    return form


def _legacy(profile):
    if profile is None:
        return {}
    return {
        "industry": profile.industry or "",
        "country": profile.country or "",
        "organization_name": profile.organization_name or "",
    }


def _template_options(profile):
    return {
        "size_options": SIZE_OPTIONS,
        "industry_options": INDUSTRY_OPTIONS,
        "industry_other": INDUSTRY_OTHER,
        "countries": COUNTRIES,
        "organization_types": ORGANIZATION_TYPES,
        "legacy_industry": (profile.industry if profile and profile.industry
                            and profile.industry not in INDUSTRY_OPTIONS else ""),
        "legacy_country": (profile.country if profile and profile.country
                           and profile.country not in COUNTRIES else ""),
    }


def _profile_kwargs(cleaned):
    # only known fields; empty optionals -> None
    return {
        "description": cleaned.get("description") or None,
        "industry": cleaned.get("industry") or None,
        "location": cleaned.get("location") or None,
        "city": cleaned.get("city") or None,
        "country": cleaned.get("country") or None,
        "organization_type": cleaned.get("organization_type") or None,
        "contact_email": cleaned.get("contact_email") or None,
        "contact_phone": cleaned.get("contact_phone") or None,
        "website": cleaned.get("website") or None,
        "organization_size": cleaned.get("organization_size") or None,
    }


@employer_profile_bp.route("/profile", methods=["GET"])
@role_required("employer")
def show_profile():
    profile = EmployerProfileRepository().get_by_user_id(session["user_id"])
    return render_template(
        "employer/profile.html",
        form=_profile_form(profile),
        errors={},
        profile=profile,
        **_template_options(profile),
    )


@employer_profile_bp.route("/dashboard", methods=["GET"])
@role_required("employer")
def dashboard():
    """FR-32: show application statistics for this employer's own listings."""
    profile = EmployerProfileRepository().get_by_user_id(session["user_id"])
    if profile is None:
        flash("Create your organization profile before viewing the dashboard.", "error")
        return redirect(url_for("employer_profile.show_profile"))

    # The service combines repository aggregates; the repository filters by profile id.
    stats = get_employer_dashboard_stats(profile.employer_profile_id)
    return render_template("employer/dashboard.html", profile=profile, stats=stats)


@employer_profile_bp.route("/profile", methods=["POST"])
@role_required("employer")
def save_profile():
    # Whitelist: only known fields are read; anything else is ignored.
    profile = EmployerProfileRepository().get_by_user_id(session["user_id"])
    raw = {field: request.form.get(field, "") for field in PROFILE_FIELDS}
    cleaned, errors = EmployerProfile.clean(raw, legacy=_legacy(profile))

    # Keep entered (cleaned/normalized) values in the form on error.
    form = {field: (cleaned.get(field) or "") for field in STORED_FIELDS}
    form["industry"] = cleaned.get("industry_choice", "")
    form["industry_custom"] = cleaned.get("industry_custom", "")

    if errors:
        flash("Please fix the highlighted fields. Nothing was saved.", "error")
        return render_template(
            "employer/profile.html",
            form=form,
            errors=errors,
            profile=profile,
            **_template_options(profile),
        ), 400

    repo = EmployerProfileRepository()
    if profile is None:
        repo.create(
            session["user_id"],
            cleaned["organization_name"],
            **_profile_kwargs(cleaned),
        )
        flash("Organization profile saved. It is pending approval.", "success")
    else:
        repo.update_by_user_id(
            session["user_id"],
            cleaned["organization_name"],
            **_profile_kwargs(cleaned),
        )
        flash("Organization profile saved.", "success")

    return redirect(url_for("employer_profile.show_profile"))
