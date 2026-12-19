from flask import Blueprint, abort, flash, redirect, render_template, session, url_for

from ...repositories.notification_repository import NotificationRepository
from ...services.auth_service import login_required

notification_bp = Blueprint("notification", __name__, url_prefix="/notifications")


@notification_bp.route("/")
@login_required
def center():
    notifications = NotificationRepository().list_for_user(session["user_id"])
    unread = sum(1 for note in notifications if note.is_unread())
    return render_template("notifications/center.html",
                           notifications=notifications, unread=unread)


@notification_bp.route("/<int:notification_id>/read", methods=["POST"])
@login_required
def mark_read(notification_id):
    note = NotificationRepository().find_for_user(notification_id, session["user_id"])
    if note is None:
        abort(404)
    NotificationRepository().mark_read(notification_id, session["user_id"])
    return redirect(url_for("notification.center"))


@notification_bp.route("/read-all", methods=["POST"])
@login_required
def mark_all_read():
    changed = NotificationRepository().mark_all_read(session["user_id"])
    if changed:
        flash("All notifications marked as read.", "success")
    else:
        flash("You have no unread notifications.", "success")
    return redirect(url_for("notification.center"))
