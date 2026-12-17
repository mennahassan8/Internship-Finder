import re

from werkzeug.security import check_password_hash, generate_password_hash

from ..db import get_db
from ..utils.constants import PASSWORD_MIN, ROLES
from ..utils.validators import (
    validate_email, validate_full_name, validate_new_password,
)

# Kept for older imports; strength rules live in validators/constants.
MIN_PASSWORD_LENGTH = PASSWORD_MIN
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
ACCOUNT_STATUSES = ("active", "suspended")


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

    @staticmethod
    def clean_registration(full_name, email, password, role):
        """Return (cleaned_without_password, errors, password).

        The password is deliberately excluded from ``cleaned`` so it can never
        be echoed back into a re-rendered form or logged with the form values.
        """
        errors = {}
        cleaned = {"full_name": "", "email": "", "role": ""}

        name, err = validate_full_name(full_name, required=True)
        cleaned["full_name"] = name
        if err:
            errors["full_name"] = err

        normalized_email, err = validate_email(
            email, required=True, field_label="Email"
        )
        cleaned["email"] = normalized_email
        if err:
            errors["email"] = err

        if role in ROLES:
            cleaned["role"] = role
        else:
            errors["role"] = "Choose Student or Employer."

        pwd_error = validate_new_password(
            password, email=normalized_email, full_name=name
        )
        if pwd_error:
            errors["password"] = pwd_error

        if not errors and User.find_by_email(normalized_email) is not None:
            errors["email"] = "An account with this email already exists."

        return cleaned, errors, password

    @staticmethod
    def validate_registration(full_name, email, password, role):
        _, errors, _ = User.clean_registration(full_name, email, password, role)
        return errors

    def authenticate(self, password):
        return check_password_hash(self.password_hash, password)

    def is_suspended(self):
        return self.account_status == "suspended"

    @staticmethod
    def register(full_name, email, password, role):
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
    def list_accounts(search=""):
        db = get_db()
        sql = ("SELECT user_id, full_name, email, role, account_status, created_at "
               "FROM users")
        params = ()
        if search:
            sql += " WHERE full_name LIKE %s OR email LIKE %s"
            like = f"%{search}%"
            params = (like, like)
        sql += " ORDER BY FIELD(role, 'admin', 'employer', 'student'), full_name"
        with db.cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchall()

    @staticmethod
    def set_status(user_id, status):
        if status not in ACCOUNT_STATUSES:
            raise ValueError(status)
        db = get_db()
        with db.cursor() as cur:
            cur.execute("UPDATE users SET account_status = %s WHERE user_id = %s",
                        (status, user_id))
        db.commit()

    @staticmethod
    def update_full_name(user_id, full_name):
        db = get_db()
        with db.cursor() as cur:
            cur.execute("UPDATE users SET full_name = %s WHERE user_id = %s", (full_name, user_id))
        db.commit()
