from werkzeug.security import check_password_hash

from ..repositories.user_repository import UserRepository
from ..utils.constants import LOGIN_PASSWORD_MAX
from ..utils.validators import validate_new_password


class PasswordChangeError(ValueError):
    def __init__(self, errors):
        super().__init__("Password change failed.")
        self.errors = errors


def check_password_change(user, current_password, new_password, confirm_password):
    errors = {}
    current_password = current_password or ""
    new_password = new_password or ""
    confirm_password = confirm_password or ""

    if not current_password:
        errors["current_password"] = "Enter your current password."
    elif (len(current_password) > LOGIN_PASSWORD_MAX
          or not check_password_hash(user.password_hash, current_password)):
        errors["current_password"] = "Your current password is incorrect."

    strength_error = validate_new_password(new_password, email=user.email,
                                           full_name=user.full_name)
    if strength_error:
        errors["new_password"] = strength_error
    elif new_password == current_password:
        errors["new_password"] = "Choose a new password that is different from your current one."

    if not confirm_password:
        errors["confirm_password"] = "Type the new password again."
    elif confirm_password != new_password:
        errors["confirm_password"] = "The two new passwords do not match."
    return errors


def change_password(user, current_password, new_password, confirm_password, *, repository=None):
    errors = check_password_change(user, current_password, new_password, confirm_password)
    if errors:
        raise PasswordChangeError(errors)
    (repository or UserRepository()).update_password(user.user_id, new_password)
