"""Basic Service Layer – authentication, permission and CSRF checks (Design Document 3.2).

Every Controller uses these decorators before calling a Model:

    @login_required                 -> any signed-in user
    @role_required("student")       -> only that role (implies login_required)
    current_user()                  -> the signed-in User object, or None

Every POST form must contain:
    <input type="hidden" name="csrf_token" value="{{ csrf_token() }}">
(base.html also adds it automatically to POST forms that forget it.)
"""
import secrets
from functools import wraps
from urllib.parse import urlparse

from flask import abort, current_app, flash, g, redirect, request, session, url_for

CSRF_FIELD = "csrf_token"


# ---------- runs before every request (registered in app/__init__.py) ----------
def check_csrf():
    """Reject POST requests that did not come from one of our own forms."""
    if not current_app.config.get("CSRF_ENABLED", True):
        return
    if request.method in ("POST", "PUT", "PATCH", "DELETE"):
        sent = request.form.get(CSRF_FIELD) or request.headers.get("X-CSRF-Token") or ""
        expected = session.get(CSRF_FIELD, "")
        if not expected or not secrets.compare_digest(sent, expected):
            # A forged request: answer 400 without creating a new session, so it
            # cannot overwrite (and sign out) the user's real session cookie.
            g.csrf_failed = True
            abort(400)


def load_current_user():
    """Re-check the signed-in account on every request (NFR-02).

    A deleted or suspended account loses its session at once, and a role
    change by the administrator takes effect on the next page.
    """
    g.user = None
    user_id = session.get("user_id")
    if user_id is None:
        return
    from ..models.user import User   # imported here to avoid a circular import

    user = User.find_by_id(user_id)
    if user is None or user.is_suspended():
        session.clear()
        g.session_ended = True
        flash("Your session has ended. Please sign in again.", "error")
        return
    g.user = user
    session["role"] = user.role
    session["full_name"] = user.full_name


# ---------- helpers for controllers and views ----------
def current_user():
    return g.get("user")


def csrf_token():
    """Token for forms; available in every template as {{ csrf_token() }}."""
    if CSRF_FIELD not in session:
        if g.get("csrf_failed"):
            return ""
        session[CSRF_FIELD] = secrets.token_urlsafe(32)
    return session[CSRF_FIELD]


def is_safe_next(url):
    """True only for a path on this site (blocks //evil.com and /\\evil.com)."""
    if not url or not url.startswith("/") or url.startswith("//") or "\\" in url:
        return False
    parts = urlparse(url)
    return not parts.scheme and not parts.netloc


# ---------- decorators ----------
def login_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            # Guest or expired session -> login page (FR-03 / UC-03 alternative flow).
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
