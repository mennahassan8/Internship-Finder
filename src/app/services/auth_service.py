"""Basic Service Layer – authentication and permission checks (Design Document 3.2).

Every Controller uses these decorators before calling a Model:

    @login_required                 -> any signed-in user
    @role_required("student")       -> only that role (implies login_required)
"""
from functools import wraps

from flask import abort, flash, redirect, request, session, url_for


def login_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            # Guest or expired session -> login page (FR-03 / UC-03 alternative flow).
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
