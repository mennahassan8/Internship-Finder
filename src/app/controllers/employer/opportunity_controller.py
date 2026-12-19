from flask import (Blueprint, abort, flash, redirect, render_template, request,
                   session, url_for)

from ...repositories.employer_profile_repository import EmployerProfileRepository
from ...repositories.opportunity_repository import OpportunityRepository
from ...models.opportunity import (REMOTE_LABELS, REMOTE_OPTIONS, TYPE_LABELS,
                                  TYPES, Opportunity)
from ...services.auth_service import role_required
from ...utils.constants import ELIGIBILITY_OPTIONS, SKILLS_BY_CATEGORY

opportunity_bp = Blueprint("opportunity", __name__, url_prefix="/employer/listings")

FORM_FIELDS = (
    "title", "description", "type", "location", "remote_status",
    "required_skills", "eligibility", "application_instructions", "deadline",
)


def _form_from_request():
    # whitelist known fields only. Skills may arrive as one hidden comma-joined
    # value and/or repeated checkbox values; both are handled by validate_skills().
    form = {field: request.form.get(field, "") for field in FORM_FIELDS}
    skill_values = request.form.getlist("required_skills")
    if skill_values:
        seen = set()
        merged = []
        for value in skill_values:
            for part in value.split(","):
                part = part.strip()
                key = part.casefold()
                if part and key not in seen:
                    seen.add(key)
                    merged.append(part)
        form["required_skills"] = ", ".join(merged)
    else:
        form["required_skills"] = ""
    return form


def _form_from_listing(listing):
    form = {
        field: ((getattr(listing, field) or "") if listing else "")
        for field in FORM_FIELDS
    }
    if listing and listing.deadline:
        due = listing.deadline
        form["deadline"] = due.isoformat() if hasattr(due, "isoformat") else str(due)
    return form


def _legacy_for_listing(listing):
    if listing is None:
        return {}
    return {"eligibility": listing.eligibility or ""}


def _current_profile():
    profile = EmployerProfileRepository().get_by_user_id(session["user_id"])
    return profile


def _profile_or_redirect():
    profile = _current_profile()
    if profile is None:
        flash("Create your organization profile before managing listings.", "error")
        return None
    return profile


def _owned_listing(opportunity_id, profile):
    listing = OpportunityRepository().get_by_id(opportunity_id)
    if listing is None or listing.employer_profile_id != profile.employer_profile_id:
        abort(404)
    return listing


def _render_editor(profile, listing=None, form=None, errors=None, status_code=200):
    if form is None:
        form = _form_from_listing(listing)
    return render_template(
        "employer/listing_editor.html",
        profile=profile,
        listing=listing,
        form=form,
        errors=errors or {},
        types=TYPES,
        type_labels=TYPE_LABELS,
        remote_options=REMOTE_OPTIONS,
        remote_labels=REMOTE_LABELS,
        skills_by_category=SKILLS_BY_CATEGORY,
        eligibility_options=ELIGIBILITY_OPTIONS,
        legacy_eligibility=(listing.eligibility if listing and listing.eligibility
                            and listing.eligibility not in ELIGIBILITY_OPTIONS else ""),
    ), status_code


def _form_data_to_kwargs(cleaned):
    return {
        "title": cleaned["title"],
        "description": cleaned.get("description") or None,
        "type": cleaned.get("type") or None,
        "location": cleaned.get("location") or None,
        "remote_status": cleaned.get("remote_status") or None,
        "required_skills": cleaned.get("required_skills") or None,
        "eligibility": cleaned.get("eligibility") or None,
        "application_instructions": cleaned.get("application_instructions") or None,
        "deadline": cleaned.get("deadline") or None,
    }

@opportunity_bp.route("", methods=["GET"])
@role_required("employer")
def listing_manager():
    profile = _profile_or_redirect()
    if profile is None:
        return redirect(url_for("employer_profile.show_profile"))

    tab = request.args.get("tab", "active").strip().lower()
    if tab not in ("active", "archived"):
        tab = "active"

    repo = OpportunityRepository()
    active_listings = repo.list_by_employer(profile.employer_profile_id)
    published = sum(1 for item in active_listings if item.status == "published")
    drafts = sum(1 for item in active_listings if item.status == "draft")
    listings = (
        repo.list_archived_by_employer(profile.employer_profile_id)
        if tab == "archived"
        else active_listings
    )
    return render_template(
        "employer/listing_manager.html",
        profile=profile,
        listings=listings,
        published_count=published,
        draft_count=drafts,
        tab=tab,
    )


@opportunity_bp.route("/new", methods=["GET"])
@role_required("employer")
def new_listing():
    profile = _profile_or_redirect()
    if profile is None:
        return redirect(url_for("employer_profile.show_profile"))
    return _render_editor(profile)


@opportunity_bp.route("/new", methods=["POST"])
@role_required("employer")
def create_listing():
    profile = _profile_or_redirect()
    if profile is None:
        return redirect(url_for("employer_profile.show_profile"))

    raw = _form_from_request()
    wants_publish = request.form.get("action") == "publish"
    # Draft save: only title required. Still validate/clean all fields.
    cleaned, errors = Opportunity.clean(
        raw,
        require_publish_fields=False,
        require_future_deadline=False,
    )
    form = {k: (cleaned.get(k) or "") for k in FORM_FIELDS}
    if errors:
        flash("Please fix the highlighted fields. Nothing was saved.", "error")
        return _render_editor(profile, form=form, errors=errors, status_code=400)

    repo = OpportunityRepository()
    opportunity_id = repo.create_draft(
        profile.employer_profile_id, **_form_data_to_kwargs(cleaned)
    )
    listing = repo.get_by_id(opportunity_id)

    if wants_publish:
        publish_errors = listing.publish_errors()
        if publish_errors:
            flash(
                "Saved as a draft. Fix the highlighted fields before publishing.",
                "error",
            )
            return _render_editor(
                profile, listing=listing, form=form, errors=publish_errors,
                status_code=400,
            )
        OpportunityRepository().publish(listing)
        flash("Opportunity published.", "success")
        return redirect(url_for("opportunity.listing_manager"))

    flash("Draft saved.", "success")
    return redirect(url_for("opportunity.listing_manager"))


@opportunity_bp.route("/<int:opportunity_id>/edit", methods=["GET"])
@role_required("employer")
def edit_listing(opportunity_id):
    profile = _profile_or_redirect()
    if profile is None:
        return redirect(url_for("employer_profile.show_profile"))

    listing = _owned_listing(opportunity_id, profile)
    if not listing.is_editable():
        flash("Only drafts and published listings can be edited.", "error")
        return redirect(url_for("opportunity.listing_manager"))
    return _render_editor(profile, listing=listing)


@opportunity_bp.route("/<int:opportunity_id>/edit", methods=["POST"])
@role_required("employer")
def update_listing(opportunity_id):
    profile = _profile_or_redirect()
    if profile is None:
        return redirect(url_for("employer_profile.show_profile"))

    listing = _owned_listing(opportunity_id, profile)
    if not listing.is_editable():
        flash("Only drafts and published listings can be edited.", "error")
        return redirect(url_for("opportunity.listing_manager"))

    raw = _form_from_request()
    wants_publish = request.form.get("action") == "publish" and listing.status == "draft"
    must_be_complete = listing.status == "published" or wants_publish

    cleaned, errors = Opportunity.clean(
        raw,
        require_publish_fields=must_be_complete,
        require_future_deadline=True,
        legacy=_legacy_for_listing(listing),
    )
    form = {k: (cleaned.get(k) or "") for k in FORM_FIELDS}
    if errors:
        flash("Please fix the highlighted fields. Nothing was saved.", "error")
        return _render_editor(
            profile, listing=listing, form=form, errors=errors, status_code=400
        )

    repo = OpportunityRepository()
    repo.update(listing, **_form_data_to_kwargs(cleaned))

    # Re-read so a publish decision uses the values just stored.
    listing = repo.get_by_id(opportunity_id)

    if wants_publish:
        publish_errors = listing.publish_errors()
        if publish_errors:
            flash(
                "Changes saved. Fix the highlighted fields before publishing.",
                "error",
            )
            return _render_editor(
                profile, listing=listing, form=form, errors=publish_errors,
                status_code=400,
            )
        OpportunityRepository().publish(listing)
        flash("Opportunity published.", "success")
        return redirect(url_for("opportunity.listing_manager"))

    flash("Listing saved.", "success")
    return redirect(url_for("opportunity.listing_manager"))


@opportunity_bp.route("/<int:opportunity_id>/publish", methods=["POST"])
@role_required("employer")
def publish_listing(opportunity_id):
    profile = _profile_or_redirect()
    if profile is None:
        return redirect(url_for("employer_profile.show_profile"))

    listing = _owned_listing(opportunity_id, profile)
    if listing.status != "draft":
        flash("Only a draft can be published.", "error")
        return redirect(url_for("opportunity.listing_manager"))

    if not profile.is_approved():
        flash(
            "Your organization is not approved yet. Publishing is locked until "
            "an administrator approves your profile.",
            "error",
        )
        return redirect(url_for("opportunity.listing_manager"))

    errors = listing.publish_errors()
    if errors:
        flash(
            "This listing cannot be published yet. Fix the highlighted fields.",
            "error",
        )
        return _render_editor(
            profile, listing=listing, errors=errors, status_code=400
        )

    listing.publish()
    flash("Opportunity published.", "success")
    return redirect(url_for("opportunity.listing_manager"))


@opportunity_bp.route("/<int:opportunity_id>/close", methods=["POST"])
@role_required("employer")
def close_listing(opportunity_id):
    profile = _profile_or_redirect()
    if profile is None:
        return redirect(url_for("employer_profile.show_profile"))

    listing = _owned_listing(opportunity_id, profile)
    if listing.status != "published":
        flash("Only a published listing can be closed.", "error")
        return redirect(url_for("opportunity.listing_manager"))

    OpportunityRepository().set_status(listing, "closed")
    flash("Listing closed.", "success")
    return redirect(url_for("opportunity.listing_manager"))


@opportunity_bp.route("/<int:opportunity_id>/archive", methods=["POST"])
@role_required("employer")
def archive_listing(opportunity_id):
    profile = _profile_or_redirect()
    if profile is None:
        return redirect(url_for("employer_profile.show_profile"))

    listing = _owned_listing(opportunity_id, profile)
    if listing.status == "published":
        flash("Close this published listing first before archiving it.", "error")
        return redirect(url_for("opportunity.listing_manager"))
    if listing.status not in ("draft", "closed"):
        flash("Only drafts and closed listings can be archived.", "error")
        return redirect(url_for("opportunity.listing_manager"))

    OpportunityRepository().set_status(listing, "archived")
    flash("Listing archived.", "success")
    return redirect(url_for("opportunity.listing_manager"))
