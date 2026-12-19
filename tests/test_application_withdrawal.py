"""Tests for the withdrawal service and its repository."""

import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from app.models.application import Application, ApplicationWithdrawalError  # noqa: E402
from app.repositories.application_repository import ApplicationRepository  # noqa: E402
from app.repositories.opportunity_search_repository import OpportunitySearchRepository  # noqa: E402
from app.repositories.search_repository import SearchRepository  # noqa: E402
from app.services import application_withdrawal_service as withdrawal_module  # noqa: E402
from app.services.application_withdrawal_service import ApplicationWithdrawalService  # noqa: E402


class FakeCursor:
    def __init__(self, one=None):
        self.one = one
        self.calls = []
        self.closed = False
        self.lastrowid = 7
        self.rowcount = 1

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.closed = True

    def execute(self, sql, params):
        self.calls.append((sql, tuple(params)))
        return 1

    def fetchone(self):
        return self.one


class FakeConnection:
    def __init__(self, one=None):
        self.cursor_obj = FakeCursor(one)
        self.commits = 0
        self.rollbacks = 0

    def cursor(self):
        return self.cursor_obj

    def commit(self):
        self.commits += 1

    def rollback(self):
        self.rollbacks += 1


class FakeRepo:
    def __init__(self, row, *, interview=False, updated=1):
        self.db = FakeConnection()
        self.row = row
        self.interview = interview
        self.updated = updated
        self.calls = []
        self.commits = 0
        self.rollbacks = 0

    def withdrawal_detail(self, application_id, student_profile_id, user_id):
        self.calls.append(("detail", application_id, student_profile_id, user_id))
        return self.row

    def has_scheduled_interview(self, application_id):
        self.calls.append(("interview", application_id))
        return self.interview

    def mark_withdrawn(self, application_id, student_profile_id, old_status, *, commit=True):
        self.calls.append(("mark", application_id, student_profile_id, old_status, commit))
        return self.updated

    def record_status_change(self, application_id, old_status, new_status,
                             changed_by, change_note=None, *, commit=True):
        self.calls.append(("history", application_id, old_status, new_status,
                           changed_by, change_note, commit))
        return 1

    def commit(self):
        self.commits += 1

    def rollback(self):
        self.rollbacks += 1


ROW = {
    "current_status": "submitted",
    "opportunity_title": "Backend Intern",
    "employer_user_id": 9,
    "student_name": "Sara Ali",
}


def test_service_withdraws_updates_history_and_notifies(monkeypatch):
    notifications = []

    def fake_notify(user_id, kind, message, *, db=None, commit=True):
        notifications.append((user_id, kind, message, db, commit))

    monkeypatch.setattr(withdrawal_module, "notify", fake_notify)
    repo = FakeRepo(dict(ROW))

    assert ApplicationWithdrawalService(repo).withdraw(4, 2, 7) is True

    assert ("detail", 4, 2, 7) in repo.calls
    assert ("mark", 4, 2, "submitted", False) in repo.calls
    assert ("history", 4, "submitted", "withdrawn", 7,
            "Application withdrawn by student", False) in repo.calls
    assert repo.commits == 1
    assert repo.rollbacks == 0
    assert notifications == [(9, "application_withdrawn",
                              "Sara Ali withdrew their application for Backend Intern.",
                              repo.db, False)]


@pytest.mark.parametrize("status", ["accepted", "rejected", "withdrawn"])
def test_service_rejects_terminal_statuses(status):
    repo = FakeRepo({**ROW, "current_status": status})

    with pytest.raises(ApplicationWithdrawalError, match="no longer be withdrawn"):
        ApplicationWithdrawalService(repo).withdraw(4, 2, 7)

    assert repo.rollbacks == 1
    assert repo.commits == 0
    assert not any(call[0] in ("mark", "history") for call in repo.calls)


def test_service_rejects_scheduled_interview():
    repo = FakeRepo(dict(ROW), interview=True)

    with pytest.raises(ApplicationWithdrawalError, match="interview"):
        ApplicationWithdrawalService(repo).withdraw(4, 2, 7)

    assert repo.rollbacks == 1
    assert ("mark", 4, 2, "submitted", False) not in repo.calls


def test_service_returns_false_for_missing_application():
    repo = FakeRepo(None)

    assert ApplicationWithdrawalService(repo).withdraw(4, 2, 7) is False
    assert repo.rollbacks == 1
    assert repo.commits == 0
    assert not any(call[0] in ("mark", "history") for call in repo.calls)


def test_service_rolls_back_when_status_changed(monkeypatch):
    monkeypatch.setattr(withdrawal_module, "notify", lambda *a, **k: pytest.fail("notified"))
    repo = FakeRepo(dict(ROW), updated=0)

    with pytest.raises(ApplicationWithdrawalError, match="changed"):
        ApplicationWithdrawalService(repo).withdraw(4, 2, 7)

    assert repo.rollbacks == 1
    assert ("history", 4, "submitted", "withdrawn", 7,
            "Application withdrawn by student", False) not in repo.calls


def test_withdrawable_status_rules():
    assert Application.is_withdrawable("submitted")
    assert Application.is_withdrawable("under_review")
    assert Application.is_withdrawable("shortlisted")
    assert not Application.is_withdrawable("accepted")
    assert not Application.is_withdrawable("withdrawn")


def test_application_repository_write_sql_uses_owned_rows_and_no_extra_commit():
    conn = FakeConnection()
    repo = ApplicationRepository(conn)

    assert repo.mark_withdrawn(4, 2, "submitted", commit=False) == 1
    sql, params = conn.cursor_obj.calls[0]
    assert "current_status = 'withdrawn'" in sql
    assert "student_profile_id = %s" in sql
    assert params == (4, 2, "submitted")
    assert conn.commits == 0


def test_application_repository_reads_lock_the_owned_application():
    conn = FakeConnection({"current_status": "submitted"})
    repo = ApplicationRepository(conn)

    assert repo.withdrawal_detail(4, 2, 7) == {"current_status": "submitted"}
    sql, params = conn.cursor_obj.calls[0]
    assert "FOR UPDATE" in sql
    assert params == (4, 2, 7)


def test_search_repository_delegates_without_inventing_db_argument(monkeypatch):
    captured = {}

    def fake_search(**kwargs):
        captured.update(kwargs)
        return []

    monkeypatch.setattr(OpportunitySearchRepository, "search", staticmethod(fake_search))

    assert SearchRepository().search(q="python") == []
    assert captured == {"q": "python"}

    conn = object()
    assert SearchRepository(conn).search(q="python") == []
    assert captured == {"q": "python", "db": conn}
