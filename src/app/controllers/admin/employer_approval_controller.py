from flask import Blueprint, abort, flash, redirect, render_template, request, session, url_for

from ...models.employer_profile import EmployerProfile
from ...models.moderation_action import ACTION_LABELS, ModerationAction
from ...services.auth_service import role_required
from ...services.notification_service import notify
from ...utils.validators import validate_admin_note

employer_approval_bp = Blueprint("employer_approval", __name__, url_prefix="/admin/employers")

DECISIONS = {
    "approve": ("approved", "approve_employer", "employer_approved",
                "Your organization {name} was approved. You can now publish opportunities."),
    "reject": ("rejected", "reject_employer", "employer_rejected",
               "Your organization {name} was not approved. You can update your profile, "
               "but publishing stays locked."),
}


@employer_approval_bp.route("")
@role_required("admin")
def pending_employers():
    pending = EmployerProfile.list_pending()
    history = ModerationAction.list_recent(("approve_employer", "reject_employer"))
    return render_template("admin/pending_employers.html", pending=pending,
                           history=history, labels=ACTION_LABELS)


@employer_approval_bp.route("/<int:employer_profile_id>/<decision>", methods=["POST"])
@role_required("admin")
def decide(employer_profile_id, decision):
    if decision not in DECISIONS:
        abort(404)
    profile = EmployerProfile.find_by_id(employer_profile_id)
    if profile is None:
        abort(404)
    if profile.verification_status != "pending":
        flash(f"{profile.organization_name} was already {profile.verification_status}.", "error")
        return redirect(url_for("employer_approval.pending_employers"))

    note, note_error = validate_admin_note(request.form.get("note", ""))
    if note_error:
        flash(note_error, "error")
        return redirect(url_for("employer_approval.pending_employers"))

    status, action_type, notification_type, message = DECISIONS[decision]
    EmployerProfile.set_verification(employer_profile_id, status)
    ModerationAction.record(session["user_id"], action_type,
                            target_user_id=profile.user_id,
                            action_note=note)
    notify(profile.user_id, notification_type, message.format(name=profile.organization_name))
    flash(f"{profile.organization_name} was {status}.", "success")
    return redirect(url_for("employer_approval.pending_employers"))
