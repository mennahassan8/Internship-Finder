from __future__ import annotations

from typing import Any

from werkzeug.security import generate_password_hash

from ..models.user import ACCOUNT_STATUSES, User
from .base_repository import BaseRepository

ACCOUNT_LIST_COLUMNS = "user_id, full_name, email, role, account_status, created_at"


class UserRepository(BaseRepository):

    def get_by_id(self, user_id: int) -> User | None:
        row = self._fetch_one("SELECT * FROM users WHERE user_id = %s", (user_id,))
        return self._build(User, row)

    def find_by_email(self, email: str) -> User | None:
        row = self._fetch_one("SELECT * FROM users WHERE email = %s", (email.lower(),))
        return self._build(User, row)

    def email_exists(self, email: str) -> bool:
        row = self._fetch_one("SELECT 1 AS found FROM users WHERE email = %s", (email.lower(),))
        return row is not None

    def create(self, full_name: str, email: str, password: str, role: str,
               *, commit: bool = True) -> int:
        result = self._execute(
            "INSERT INTO users (full_name, email, password_hash, role) "
            "VALUES (%s, %s, %s, %s)",
            (full_name, email.lower(), generate_password_hash(password), role),
            commit=commit,
        )
        return int(result.lastrowid)

    def list_accounts(self, search: str = "") -> list[dict[str, Any]]:
        sql = f"SELECT {ACCOUNT_LIST_COLUMNS} FROM users"
        params: tuple = ()
        if search:
            sql += " WHERE full_name LIKE %s OR email LIKE %s"
            like = f"%{search}%"
            params = (like, like)
        sql += " ORDER BY FIELD(role, 'admin', 'employer', 'student'), full_name"
        return self._fetch_all(sql, params)

    def set_status(self, user_id: int, status: str, *, commit: bool = True) -> int:
        if status not in ACCOUNT_STATUSES:
            raise ValueError(status)
        return self._execute(
            "UPDATE users SET account_status = %s WHERE user_id = %s",
            (status, user_id), commit=commit,
        ).rowcount

    def update_full_name(self, user_id: int, full_name: str, *, commit: bool = True) -> int:
        return self._execute(
            "UPDATE users SET full_name = %s WHERE user_id = %s",
            (full_name, user_id), commit=commit,
        ).rowcount

    def update_password(self, user_id: int, new_password: str, *, commit: bool = True) -> int:
        return self._execute(
            "UPDATE users SET password_hash = %s WHERE user_id = %s",
            (generate_password_hash(new_password), user_id), commit=commit,
        ).rowcount
