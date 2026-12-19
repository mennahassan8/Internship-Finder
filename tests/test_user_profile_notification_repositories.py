from datetime import datetime

import pytest
from werkzeug.security import check_password_hash

from app.models.notification import Notification
from app.models.student_profile import StudentProfile
from app.models.user import User
from app.repositories import NotificationRepository, StudentProfileRepository, UserRepository
from test_base_repository import FakeConnection

USER_ROW = {"user_id": 3, "full_name": "Sara Ali", "email": "sara@example.com",
            "password_hash": "x", "role": "student", "account_status": "active",
            "created_at": datetime(2026, 12, 1)}
PROFILE_ROW = {"student_profile_id": 5, "user_id": 3, "university": "Zewail City",
               "program": "CS", "graduation_year": 2027, "skills": "Python",
               "interests": None, "experience_summary": None}
NOTE_ROW = {"notification_id": 9, "user_id": 3, "message": "Hi", "notification_type":
            "application_status", "created_at": datetime(2026, 12, 1), "read_at": None}


def last_call(conn):
    return conn.cursors[-1].calls[-1]


def test_user_get_by_id_returns_model():
    conn = FakeConnection(one=USER_ROW)
    user = UserRepository(conn).get_by_id(3)
    assert isinstance(user, User) and user.email == "sara@example.com"
    assert last_call(conn) == ("SELECT * FROM users WHERE user_id = %s", (3,))


def test_user_find_by_email_lowercases_and_handles_missing():
    conn = FakeConnection(one=None)
    assert UserRepository(conn).find_by_email("SARA@Example.com") is None
    assert last_call(conn)[1] == ("sara@example.com",)


def test_user_email_exists():
    assert UserRepository(FakeConnection(one={"found": 1})).email_exists("a@b.com") is True
    assert UserRepository(FakeConnection(one=None)).email_exists("a@b.com") is False


def test_user_create_hashes_password_and_commits():
    conn = FakeConnection()
    new_id = UserRepository(conn).create("Sara Ali", "Sara@Example.com", "StrongPass123!", "student")
    sql, params = last_call(conn)
    assert new_id == 7 and conn.commits == 1
    assert sql.startswith("INSERT INTO users")
    assert params[1] == "sara@example.com"
    assert params[2] != "StrongPass123!" and check_password_hash(params[2], "StrongPass123!")


def test_user_create_can_join_a_service_transaction():
    conn = FakeConnection()
    UserRepository(conn).create("Sara Ali", "s@example.com", "StrongPass123!", "student",
                                commit=False)
    assert conn.commits == 0


def test_user_list_accounts_with_and_without_search():
    conn = FakeConnection(rows=[USER_ROW])
    repo = UserRepository(conn)
    assert repo.list_accounts() == [USER_ROW]
    assert "WHERE" not in last_call(conn)[0]
    repo.list_accounts("sara")
    sql, params = last_call(conn)
    assert "full_name LIKE %s OR email LIKE %s" in sql and params == ("%sara%", "%sara%")


def test_user_set_status_validates():
    conn = FakeConnection()
    repo = UserRepository(conn)
    assert repo.set_status(3, "suspended") == 1
    assert last_call(conn)[1] == ("suspended", 3)
    with pytest.raises(ValueError):
        repo.set_status(3, "deleted")


def test_user_update_full_name_and_password():
    conn = FakeConnection()
    repo = UserRepository(conn)
    repo.update_full_name(3, "Sara Hassan")
    assert last_call(conn)[1] == ("Sara Hassan", 3)
    repo.update_password(3, "NewStrong456!")
    sql, params = last_call(conn)
    assert sql.startswith("UPDATE users SET password_hash")
    assert check_password_hash(params[0], "NewStrong456!") and params[1] == 3
    assert conn.commits == 2


def test_write_error_rolls_back():
    conn = FakeConnection(cursor_error=RuntimeError("boom"))
    with pytest.raises(RuntimeError):
        UserRepository(conn).update_full_name(3, "X")
    assert conn.rollbacks == 1 and conn.commits == 0


def test_profile_reads_return_models():
    conn = FakeConnection(one=PROFILE_ROW)
    repo = StudentProfileRepository(conn)
    assert isinstance(repo.get_by_user_id(3), StudentProfile)
    assert repo.get_by_id(5).university == "Zewail City"


def test_profile_get_or_create_creates_when_missing():
    calls = {"n": 0}

    class Conn(FakeConnection):
        def cursor(self):
            cursor = super().cursor()
            calls["n"] += 1
            cursor.one = None if calls["n"] == 1 else PROFILE_ROW
            return cursor

    conn = Conn()
    profile = StudentProfileRepository(conn).get_or_create(3)
    assert profile.student_profile_id == 5
    assert conn.cursors[1].calls[0] == ("INSERT INTO student_profiles (user_id) VALUES (%s)", (3,))


def test_profile_update_writes_all_fields():
    conn = FakeConnection()
    profile = StudentProfile(**PROFILE_ROW)
    profile.skills = "Python, SQL"
    StudentProfileRepository(conn).update(profile)
    assert last_call(conn)[1] == ("Zewail City", "CS", 2027, "Python, SQL", None, None, 5)
    assert conn.commits == 1


def test_notification_create_and_list():
    conn = FakeConnection(rows=[NOTE_ROW])
    repo = NotificationRepository(conn)
    assert repo.create(3, "application_status", "Hi") == 7
    assert last_call(conn)[1] == (3, "Hi", "application_status")
    notes = repo.list_for_user(3)
    assert isinstance(notes[0], Notification) and notes[0].is_unread()


def test_notification_unread_count_and_find():
    assert NotificationRepository(FakeConnection(one={"total": 4})).unread_count(3) == 4
    assert NotificationRepository(FakeConnection(one=None)).unread_count(3) == 0
    conn = FakeConnection(one=NOTE_ROW)
    assert NotificationRepository(conn).find_for_user(9, 3).message == "Hi"
    assert last_call(conn)[1] == (9, 3)


def test_notification_mark_read_only_touches_owner_rows():
    conn = FakeConnection(rowcount=2)
    repo = NotificationRepository(conn)
    repo.mark_read(9, 3)
    assert "user_id = %s AND read_at IS NULL" in last_call(conn)[0]
    assert repo.mark_all_read(3) == 2


def test_notification_shares_a_service_connection():
    conn = FakeConnection()
    NotificationRepository(conn).create(3, "listing_hidden", "Hidden", commit=False)
    assert conn.commits == 0


def test_model_shims_have_no_sql():
    import inspect

    import app.models.notification as notification_module
    import app.models.student_profile as profile_module
    import app.models.user as user_module

    for module in (user_module, profile_module, notification_module):
        source = inspect.getsource(module)
        assert "get_db" not in source and "execute(" not in source
