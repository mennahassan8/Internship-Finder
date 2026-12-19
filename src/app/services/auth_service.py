import secrets
from functools import wraps
from urllib.parse import urlparse

from flask import abort, current_app, flash, g, redirect, request, session, url_for

CSRF_FIELD = "csrf_token"


def check_csrf():
    if not current_app.config.get("CSRF_ENABLED", True):
        return
    if request.method in ("POST", "PUT", "PATCH", "DELETE"):
        sent = request.form.get(CSRF_FIELD) or request.headers.get("X-CSRF-Token") or ""
        expected = session.get(CSRF_FIELD, "")
        if not expected or not secrets.compare_digest(sent, expected):
            g.csrf_failed = True
            abort(400)


def load_current_user():
    g.user = None
    user_id = session.get("user_id")
    if user_id is None:
        return
    from ..repositories.user_repository import UserRepository

    user = UserRepository().get_by_id(user_id)
    if user is None or user.is_suspended():
        session.clear()
        g.session_ended = True
        flash("Your session has ended. Please sign in again.", "error")
        return
    g.user = user
    session["role"] = user.role
    session["full_name"] = user.full_name


def current_user():
    return g.get("user")


def csrf_token():
    if CSRF_FIELD not in session:
        if g.get("csrf_failed"):
            return ""
        session[CSRF_FIELD] = secrets.token_urlsafe(32)
    return session[CSRF_FIELD]


def is_safe_next(url):
    if not url or not url.startswith("/") or url.startswith("//") or "\\" in url:
        return False
    parts = urlparse(url)
    return not parts.scheme and not parts.netloc


ROLE_AREAS = {"/student": "student", "/employer": "employer", "/admin": "admin"}


def next_allowed_for_role(url, role):
    if not is_safe_next(url):
        return False
    path = urlparse(url).path
    for prefix, owner in ROLE_AREAS.items():
        if path == prefix or path.startswith(prefix + "/"):
            return owner == role
    return True


def login_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            if not g.get("session_ended"):
                flash("Please sign in to continue.", "error")
            return redirect(url_for("auth.login", next=request.path))
        return view(*args, **kwargs)
    return wrapper


def role_required(*roles):
    def decorator(view):
        @wraps(view)
        @login_required
        def wrapper(*args, **kwargs):
            if session.get("role") not in roles:
                abort(403)
            return view(*args, **kwargs)
        return wrapper
    return decorator
