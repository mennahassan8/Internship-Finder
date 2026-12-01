"""AuthController – FR-01 Register, FR-02 Log In (FR-03 Log Out comes next).

Receives the request, validates it through the User Model,
and chooses the View or redirect. No SQL here.
"""
from flask import Blueprint, flash, redirect, render_template, request, session, url_for

from ..models.user import User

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

    User.register(form["full_name"], form["email"], password, form["role"])
    # TODO (with Fedaa): for employers, create the pending EmployerProfile
    # with form["organization_name"] once her EmployerProfile model is ready.

    flash("Account created successfully. Please log in.", "success")
    return redirect(url_for("auth.login"))


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    """FR-02: a registered user signs in with email and password."""
    if "user_id" in session:
        return redirect(url_for("main.home"))

    if request.method == "GET":
        return render_template("auth/login.html", email="")

    email = request.form.get("email", "").strip()
    password = request.form.get("password", "")

    user = User.find_by_email(email) if email else None
    if user is None or not user.authenticate(password):
        # Generic message: never reveal which value was wrong.
        flash("Invalid email or password.", "error")
        return render_template("auth/login.html", email=email), 401

    if user.is_suspended():
        flash("Your account is suspended. Please contact the administrator.", "error")
        return render_template("auth/login.html", email=email), 403

    session.clear()
    session["user_id"] = user.user_id
    session["role"] = user.role
    session["full_name"] = user.full_name
    return redirect(url_for("main.home"))
