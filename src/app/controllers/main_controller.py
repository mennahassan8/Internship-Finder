"""MainController – public landing page and the role home page after login."""
from flask import Blueprint, current_app, redirect, render_template, session, url_for

from ..services.auth_service import login_required

main_bp = Blueprint("main", __name__)


@main_bp.route("/")
def landing():
    # Show the search box once Nehal's SearchController (endpoint "search.search") exists.
    search_url = url_for("search.search") if "search.search" in current_app.view_functions else None
    return render_template("main/landing.html", search_url=search_url)


@main_bp.route("/home")
@login_required
def home():
    """Send a signed-in user to the home page of their role (FR-02)."""
    if session.get("role") == "student":
        return redirect(url_for("student.dashboard"))
    # Employer and admin dashboards are built by other members; temporary page until then.
    return render_template("main/home.html")
