from app.models.application import ApplicationWithdrawalError
from app.repositories.application_repository import ApplicationRepository


class _ScriptedCursor:
    def __init__(self, connection, response):
        self.connection = connection
        self.response = response
        self.lastrowid = response.get("lastrowid")
        self.rowcount = response.get("rowcount", 0)

    def execute(self, sql, params=()):
        self.connection.executed.append((sql, params))

    def fetchone(self):
        return self.response.get("row")

    def close(self):
        pass


class _ScriptedConnection:
    def __init__(self, responses):
        self.responses = list(responses)
        self.executed = []
        self.commits = 0
        self.rollbacks = 0

    def cursor(self):
        return _ScriptedCursor(self, self.responses.pop(0))

    def commit(self):
        self.commits += 1

    def rollback(self):
        self.rollbacks += 1


def test_withdraw_updates_history_and_notifies_in_one_transaction(monkeypatch):
    connection = _ScriptedConnection([
        {
            "row": {
                "current_status": "shortlisted",
                "opportunity_title": "Software Intern",
                "employer_user_id": 21,
                "student_name": "Sara Ali",
            },
        },
        {"row": None},
        {"rowcount": 1},
        {"lastrowid": 31, "rowcount": 1},
    ])
    notifications = []

    def record_notification(*args, **kwargs):
        notifications.append((args, kwargs))

    monkeypatch.setattr(
        "app.services.notification_service.notify", record_notification
    )

    assert ApplicationRepository(connection).withdraw(12, 4, 8) is True

    assert "AND sp.user_id = %s" in connection.executed[0][0]
    assert connection.executed[0][1] == (12, 4, 8)
    assert "SET current_status = 'withdrawn'" in connection.executed[2][0]
    assert connection.executed[3][1] == (
        12, 8, "shortlisted", "withdrawn", "Application withdrawn by student",
    )
    assert len(notifications) == 1
    args, kwargs = notifications[0]
    assert args[:2] == (21, "application_withdrawn")
    assert kwargs == {"db": connection, "commit": False}
    assert connection.commits == 1
    assert connection.rollbacks == 0


def test_withdraw_rolls_back_when_a_scheduled_interview_exists(monkeypatch):
    connection = _ScriptedConnection([
        {
            "row": {
                "current_status": "submitted",
                "opportunity_title": "Software Intern",
                "employer_user_id": 21,
                "student_name": "Sara Ali",
            },
        },
        {"row": {"1": 1}},
    ])
    notifications = []
    monkeypatch.setattr(
        "app.services.notification_service.notify",
        lambda *args, **kwargs: notifications.append((args, kwargs)),
    )

    try:
        ApplicationRepository(connection).withdraw(12, 4, 8)
    except ApplicationWithdrawalError as exc:
        assert "interview has been scheduled" in str(exc)
    else:
        raise AssertionError("A scheduled interview must prevent withdrawal.")

    assert len(connection.executed) == 2
    assert connection.commits == 0
    assert connection.rollbacks == 1
    assert notifications == []
