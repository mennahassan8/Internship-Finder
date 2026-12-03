from flask import Blueprint, current_app, redirect, render_template, session, url_for

from ..services.auth_service import login_required

main_bp = Blueprint("main", __name__)


@main_bp.route("/")
def landing():
    search_url = url_for("search.search") if "search.search" in current_app.view_functions else None
    return render_template("main/landing.html", search_url=search_url)


@main_bp.route("/home")
@login_required
def home():
    if session.get("role") == "student":
        return redirect(url_for("student.dashboard"))
    return render_template("main/home.html")
