
from werkzeug.security import check_password_hash

from ..utils.constants import PASSWORD_MIN, ROLES
from ..utils.validators import (
    validate_email, validate_full_name, validate_new_password,
)

MIN_PASSWORD_LENGTH = PASSWORD_MIN  # kept for older imports; strength rule lives in validators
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
    def _repo():
        from ..repositories.user_repository import UserRepository

        return UserRepository()

    @staticmethod
    def register(full_name, email, password, role):
        return User._repo().create(full_name, email, password, role)

    @staticmethod
    def find_by_email(email):
        return User._repo().find_by_email(email)

    @staticmethod
    def find_by_id(user_id):
        return User._repo().get_by_id(user_id)

    @staticmethod
    def list_accounts(search=""):
        return User._repo().list_accounts(search)

    @staticmethod
    def set_status(user_id, status):
        User._repo().set_status(user_id, status)

    @staticmethod
    def update_full_name(user_id, full_name):
        User._repo().update_full_name(user_id, full_name)
