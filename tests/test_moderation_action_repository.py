"""Unit tests for ModerationActionRepository (fake connection, no MySQL)."""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from app.models.moderation_action import ModerationAction  # noqa: E402
from app.repositories.moderation_action_repository import (  # noqa: E402
    ModerationActionRepository,
)
from test_base_repository import FakeConnection  # noqa: E402


def test_record_validates_type_trims_note_and_is_parameterized():
    conn = FakeConnection()
    repo = ModerationActionRepository(conn)

    action_id = repo.record(20, "hide_listing", opportunity_id=4,
                            report_id=2, action_note="  Spam  ")

    assert action_id == 7
    sql, params = conn.cursors[0].calls[0]
    assert "INSERT INTO moderation_actions" in sql and "Spam" not in sql
    assert params == (20, 2, 4, None, "hide_listing", "Spam")
    assert conn.commits == 1

    try:
        repo.record(20, "unknown-action")
    except ValueError:
        pass
    else:
        raise AssertionError("invalid action type must be rejected")


def test_list_recent_returns_domain_objects_with_parameterized_in_clause():
    conn = FakeConnection(rows=[{
        "action_id": 1, "action_type": "hide_listing", "action_note": None,
        "created_at": None, "report_id": 2, "opportunity_id": 4,
        "target_user_id": None, "admin_name": "Admin", "target_name": None,
        "target_email": None, "opportunity_title": "Intern",
    }])
    repo = ModerationActionRepository(conn)

    items = repo.list_recent(("hide_listing", "dismiss_report"), limit=5)

    assert len(items) == 1
    assert isinstance(items[0], ModerationAction)
    assert items[0].opportunity_title == "Intern"
    assert items[0].action_label() == "Hid listing"
    sql, params = conn.cursors[0].calls[0]
    assert "IN (%s, %s)" in sql
    assert params == ("hide_listing", "dismiss_report", 5)
    assert conn.commits == 0


def test_list_recent_with_no_types_does_not_touch_database():
    conn = FakeConnection()
    assert ModerationActionRepository(conn).list_recent([]) == []
    assert conn.cursors == []
