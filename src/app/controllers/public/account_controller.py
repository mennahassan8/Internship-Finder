from flask import Blueprint, flash, g, redirect, render_template, request, session, url_for

from ...services.account_service import PasswordChangeError, change_password as change_user_password
from ...services.auth_service import login_required

account_bp = Blueprint("account", __name__, url_prefix="/account")


@account_bp.route("/password", methods=["GET", "POST"])
@login_required
def change_password():
    if request.method == "GET":
        return render_template("auth/change_password.html", errors={})

    user = g.user
    try:
        change_user_password(
            user,
            request.form.get("current_password", ""),
            request.form.get("new_password", ""),
            request.form.get("confirm_password", ""),
        )
    except PasswordChangeError as exc:
        flash("Your password was not changed. Please fix the highlighted fields.", "error")
        return render_template("auth/change_password.html", errors=exc.errors), 400

    session.clear()
    session.permanent = True
    session["user_id"] = user.user_id
    session["role"] = user.role
    session["full_name"] = user.full_name
    flash("Your password was changed.", "success")
    return redirect(url_for("main.home"))
