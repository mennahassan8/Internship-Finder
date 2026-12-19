from flask import Blueprint, flash, redirect, render_template, request, session, url_for

from ...models.employer_profile import EmployerProfile
from ...repositories.student_profile_repository import StudentProfileRepository
from ...repositories.user_repository import UserRepository
from ...models.user import User
from ...services.auth_service import next_allowed_for_role
from ...utils.constants import EMAIL_MAX, LOGIN_PASSWORD_MAX

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if "user_id" in session:
        return redirect(url_for("main.home"))

    if request.method == "GET":
        return render_template("auth/register.html", form={}, errors={})

    form = {
        "full_name": request.form.get("full_name", ""),
        "email": request.form.get("email", ""),
        "role": request.form.get("role", "student"),
        "organization_name": request.form.get("organization_name", "").strip(),
    }
    password = request.form.get("password", "")

    cleaned, errors, password = User.clean_registration(
        form["full_name"], form["email"], password, form["role"]
    )
    form.update(cleaned)  # normalized values only; password is never echoed
    if form["role"] == "employer" and not form["organization_name"]:
        errors["organization_name"] = "Organization name is required for employers."

    if errors:
        return render_template("auth/register.html", form=form, errors=errors), 400

    user_id = UserRepository().create(form["full_name"], form["email"], password, form["role"])
    if form["role"] == "student":
        StudentProfileRepository().create_empty(user_id)
    else:
        EmployerProfile.create_pending(user_id, form["organization_name"])

    flash("Account created successfully. Please sign in.", "success")
    return redirect(url_for("auth.login"))


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if "user_id" in session:
        return redirect(url_for("main.home"))

    next_page = request.values.get("next", "")

    if request.method == "GET":
        return render_template("auth/login.html", email="", next=next_page)

    email = request.form.get("email", "").strip()
    password = request.form.get("password", "")

    too_long = len(email) > EMAIL_MAX or len(password) > LOGIN_PASSWORD_MAX
    user = UserRepository().find_by_email(email) if email and not too_long else None
    if user is None or not user.authenticate(password):
        flash("Invalid email or password.", "error")
        return render_template("auth/login.html", email=email, next=next_page), 401

    if user.is_suspended():
        flash("Your account is suspended. Please contact the administrator.", "error")
        return render_template("auth/login.html", email=email, next=next_page), 403

    session.clear()
    session.permanent = True
    session["user_id"] = user.user_id
    session["role"] = user.role
    session["full_name"] = user.full_name

    if next_allowed_for_role(next_page, user.role):
        return redirect(next_page)
    return redirect(url_for("main.home"))


@auth_bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("You have been signed out.", "success")
    return redirect(url_for("main.landing"))
