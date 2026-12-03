"""User Model – table `users` (Design Document 4.4.3).

The only place that reads/writes the users table.
"""
import re

from werkzeug.security import check_password_hash, generate_password_hash

from ..db import get_db

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
ROLES = ("student", "employer")          # roles a guest may register as
MIN_PASSWORD_LENGTH = 8


class User:
    def __init__(self, user_id, full_name, email, password_hash, role,
                 account_status, created_at=None):
        self.user_id = user_id
        self.full_name = full_name
        self.email = email
        self.password_hash = password_hash
        self.role = role
        self.account_status = account_status
        self.created_at = created_at

    # ---------- business rules ----------
    @staticmethod
    def validate_registration(full_name, email, password, role):
        """Return a dict {field: error message}. Empty dict = valid."""
        errors = {}
        if not full_name:
            errors["full_name"] = "Full name is required."
        elif len(full_name) > 100:
            errors["full_name"] = "Full name must be at most 100 characters."

        if not email:
            errors["email"] = "Email is required."
        elif len(email) > 120 or not EMAIL_PATTERN.match(email):
            errors["email"] = "Enter a valid email address."
        elif User.find_by_email(email) is not None:
            errors["email"] = "An account with this email already exists."

        if not password:
            errors["password"] = "Password is required."
        elif len(password) < MIN_PASSWORD_LENGTH:
            errors["password"] = f"Password must be at least {MIN_PASSWORD_LENGTH} characters."

        if role not in ROLES:
            errors["role"] = "Choose Student or Employer."
        return errors

    def authenticate(self, password):
        """True if the password matches the stored hash."""
        return check_password_hash(self.password_hash, password)

    def is_suspended(self):
        return self.account_status == "suspended"

    # ---------- persistence ----------
    @staticmethod
    def register(full_name, email, password, role):
        """Insert a new user with a hashed password. Returns the new user_id."""
        db = get_db()
        with db.cursor() as cur:
            cur.execute(
                "INSERT INTO users (full_name, email, password_hash, role) "
                "VALUES (%s, %s, %s, %s)",
                (full_name, email.lower(), generate_password_hash(password), role),
            )
            user_id = cur.lastrowid
        db.commit()
        return user_id

    @staticmethod
    def find_by_email(email):
        db = get_db()
        with db.cursor() as cur:
            cur.execute("SELECT * FROM users WHERE email = %s", (email.lower(),))
            row = cur.fetchone()
        return User(**row) if row else None

    @staticmethod
    def find_by_id(user_id):
        db = get_db()
        with db.cursor() as cur:
            cur.execute("SELECT * FROM users WHERE user_id = %s", (user_id,))
            row = cur.fetchone()
        return User(**row) if row else None

    @staticmethod
    def update_full_name(user_id, full_name):
        db = get_db()
        with db.cursor() as cur:
            cur.execute("UPDATE users SET full_name = %s WHERE user_id = %s", (full_name, user_id))
        db.commit()
