"""AuthController – FR-01 Register, FR-02 Log In, FR-03 Log Out.

Receives the request, validates it through the User Model,
and chooses the View or redirect. No SQL here.
"""
from flask import Blueprint, flash, redirect, render_template, request, session, url_for

from ..models.student_profile import StudentProfile
from ..models.user import User
from ..services.auth_service import is_safe_next

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    """FR-01: a guest creates a Student or Employer account."""
    if "user_id" in session:
        return redirect(url_for("main.home"))

    if request.method == "GET":
        return render_template("auth/register.html", form={}, errors={})

    form = {
        "full_name": request.form.get("full_name", "").strip(),
        "email": request.form.get("email", "").strip(),
        "role": request.form.get("role", "student"),
        "organization_name": request.form.get("organization_name", "").strip(),
    }
    password = request.form.get("password", "")

    errors = User.validate_registration(
        form["full_name"], form["email"], password, form["role"]
    )
    if form["role"] == "employer" and not form["organization_name"]:
        errors["organization_name"] = "Organization name is required for employers."

    if errors:
        # Alternative flow: show field errors, create nothing.
        return render_template("auth/register.html", form=form, errors=errors), 400

    user_id = User.register(form["full_name"], form["email"], password, form["role"])
    if form["role"] == "student":
        # Every student gets a profile row, so CVs and applications can link to it.
        StudentProfile.create_empty(user_id)
    # TODO (with Fedaa): for employers, create the pending EmployerProfile
    # with form["organization_name"] once her EmployerProfile model is ready.

    flash("Account created successfully. Please sign in.", "success")
    return redirect(url_for("auth.login"))


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    """FR-02: a registered user signs in with email and password."""
    if "user_id" in session:
        return redirect(url_for("main.home"))

    next_page = request.values.get("next", "")

    if request.method == "GET":
        return render_template("auth/login.html", email="", next=next_page)

    email = request.form.get("email", "").strip()
    password = request.form.get("password", "")

    user = User.find_by_email(email) if email else None
    if user is None or not user.authenticate(password):
        # Generic message: never reveal which value was wrong.
        flash("Invalid email or password.", "error")
        return render_template("auth/login.html", email=email, next=next_page), 401

    if user.is_suspended():
        flash("Your account is suspended. Please contact the administrator.", "error")
        return render_template("auth/login.html", email=email, next=next_page), 403

    session.clear()
    session.permanent = True            # expires after PERMANENT_SESSION_LIFETIME
    session["user_id"] = user.user_id
    session["role"] = user.role
    session["full_name"] = user.full_name

    # Go back to the page the user wanted, but only inside this site.
    if is_safe_next(next_page):
        return redirect(next_page)
    return redirect(url_for("main.home"))


@auth_bp.route("/logout", methods=["POST"])
def logout():
    """FR-03: end the session with one action and return to the landing page."""
    session.clear()
    flash("You have been signed out.", "success")
    return redirect(url_for("main.landing"))
