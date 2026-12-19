from flask import Blueprint, abort, flash, redirect, render_template, request, session, url_for

from ...models.moderation_action import ACTION_LABELS, ModerationAction
from ...repositories.user_repository import UserRepository
from ...services.auth_service import role_required
from ...utils.validators import clean_search_query, validate_admin_note

account_admin_bp = Blueprint("account_admin", __name__, url_prefix="/admin/accounts")

CHANGES = {
    "suspend": ("suspended", "suspend"),
    "reactivate": ("active", "reactivate"),
}


@account_admin_bp.route("")
@role_required("admin")
def list_accounts():
    search = clean_search_query(request.args.get("q", ""))
    accounts = UserRepository().list_accounts(search)
    history = ModerationAction.list_recent(("suspend", "reactivate"))
    return render_template("admin/accounts.html", accounts=accounts, search=search,
                           history=history, labels=ACTION_LABELS)


@account_admin_bp.route("/<int:user_id>/<change>", methods=["POST"])
@role_required("admin")
def change_status(user_id, change):
    if change not in CHANGES:
        abort(404)
    user = UserRepository().get_by_id(user_id)
    if user is None:
        abort(404)
    if user.user_id == session["user_id"] or user.role == "admin":
        flash("Administrator accounts cannot be suspended or reactivated here.", "error")
        return redirect(url_for("account_admin.list_accounts"))

    note, note_error = validate_admin_note(request.form.get("note", ""))
    if note_error:
        flash(note_error, "error")
        return redirect(url_for("account_admin.list_accounts"))

    new_status, action_type = CHANGES[change]
    if user.account_status == new_status:
        flash(f"{user.full_name} is already {new_status}.", "error")
        return redirect(url_for("account_admin.list_accounts"))

    UserRepository().set_status(user_id, new_status)
    ModerationAction.record(session["user_id"], action_type, target_user_id=user_id,
                            action_note=note)
    flash(f"{user.full_name} is now {new_status}.", "success")
    return redirect(url_for("account_admin.list_accounts"))
