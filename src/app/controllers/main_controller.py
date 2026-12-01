"""MainController – public landing page and the role home page after login."""
from flask import Blueprint, current_app, redirect, render_template, session, url_for

main_bp = Blueprint("main", __name__)


@main_bp.route("/")
def landing():
    # Show the search box once Nehal's SearchController (endpoint "search.search") exists.
    search_url = url_for("search.search") if "search.search" in current_app.view_functions else None
    return render_template("main/landing.html", search_url=search_url)


@main_bp.route("/home")
def home():
    """Send a signed-in user to the home page of their role (FR-02)."""
    if "user_id" not in session:
        return redirect(url_for("auth.login"))
    # The student dashboard (FR-04) and employer/admin dashboards are added later;
    # until then every role sees this temporary page.
    return render_template("main/home.html")
