from datetime import date, datetime, timedelta

import pytest

from app.models.moderation_action import ModerationAction
from app.repositories.moderation_action_repository import ModerationActionRepository
from app.services.moderation_history_service import clean_history_filters, page_count
from conftest import register_and_login
from test_base_repository import FakeConnection


def action(i, action_type="suspend"):
    return ModerationAction(action_id=i, admin_id=1, action_type=action_type,
                            target_user_id=5, action_note=f"note {i}",
                            created_at=datetime(2026, 12, 10, 9, i % 60),
                            admin_name="Portal Admin", target_name="Laila Hassan",
                            target_email="laila@university.edu")


@pytest.fixture
def history_store(monkeypatch):
    store = {"actions": [action(i, t) for i, t in enumerate(
        ["approve_employer", "reject_employer", "hide_listing", "dismiss_report",
         "suspend", "reactivate"] * 5, start=1)], "calls": []}

    def matching(filters):
        rows = store["actions"]
        if filters.get("action_type"):
            rows = [a for a in rows if a.action_type == filters["action_type"]]
        return rows

    def count_history(self, **filters):
        store["calls"].append(filters)
        return len(matching(filters))

    def search_history(self, *, page=1, per_page=20, **filters):
        rows = matching(filters)
        return rows[(page - 1) * per_page: page * per_page]

    monkeypatch.setattr(ModerationActionRepository, "count_history", count_history)
    monkeypatch.setattr(ModerationActionRepository, "search_history", search_history)
    monkeypatch.setattr(ModerationActionRepository, "list_acting_admins",
                        lambda self: [{"user_id": 1, "full_name": "Portal Admin"}])
    return store


def test_filters_accept_valid_values():
    filters, page, errors = clean_history_filters({
        "action": "suspend", "admin": "1", "from": "2026-12-01", "to": "2026-12-10",
        "q": "  laila  ", "page": "2"})
    assert errors == {}
    assert filters == {"action_type": "suspend", "admin_id": 1,
                       "date_from": date(2026, 12, 1), "date_to": date(2026, 12, 10),
                       "query": "laila"}
    assert page == 2


@pytest.mark.parametrize("args,key", [
    ({"action": "delete_everything"}, "action"),
    ({"admin": "abc"}, "admin"),
    ({"admin": "0"}, "admin"),
    ({"from": "2026-02-30"}, "from"),
    ({"to": "yesterday"}, "to"),
    ({"from": (date.today() + timedelta(days=2)).isoformat()}, "from"),
    ({"from": "2026-12-10", "to": "2026-12-01"}, "to"),
])
def test_filters_reject_bad_values(args, key):
    filters, _, errors = clean_history_filters(args)
    assert key in errors
    assert not any(k in filters for k in ("action_type", "admin_id")) or key not in ("action", "admin")


def test_page_number_is_safe():
    assert clean_history_filters({"page": "-3"})[1] == 1
    assert clean_history_filters({"page": "abc"})[1] == 1
    assert clean_history_filters({"page": "99999999"})[1] == 10000
    assert page_count(0) == 1 and page_count(20) == 1 and page_count(21) == 2


def test_long_search_is_capped():
    filters, _, _ = clean_history_filters({"q": "a" * 500})
    assert len(filters["query"]) == 100


def test_repository_builds_filtered_parameterized_query():
    conn = FakeConnection(rows=[])
    repo = ModerationActionRepository(conn)
    repo.search_history(page=3, per_page=20, action_type="suspend", admin_id=1,
                        date_from=date(2026, 12, 1), date_to=date(2026, 12, 10), query="lai")
    sql, params = conn.cursors[-1].calls[-1]
    assert "ma.action_type = %s" in sql and "ma.admin_id = %s" in sql
    assert "DATE_ADD(%s, INTERVAL 1 DAY)" in sql and "LIKE %s" in sql
    assert "lai" not in sql
    assert params == ("suspend", 1, date(2026, 12, 1), date(2026, 12, 10),
                      "%lai%", "%lai%", "%lai%", "%lai%", 20, 40)


def test_repository_count_and_admins():
    conn = FakeConnection(one={"total": 7}, rows=[{"user_id": 1, "full_name": "A"}])
    repo = ModerationActionRepository(conn)
    assert repo.count_history() == 7
    assert "WHERE" not in conn.cursors[-1].calls[-1][0]
    assert repo.list_acting_admins() == [{"user_id": 1, "full_name": "A"}]


def test_guest_is_sent_to_login(client):
    resp = client.get("/admin/moderation-history")
    assert resp.status_code == 302 and "/login" in resp.headers["Location"]


@pytest.mark.parametrize("role,email", [("student", "sara@example.com"),
                                        ("employer", "hr@brightworks.com")])
def test_non_admins_are_forbidden(client, fake_db, history_store, role, email):
    register_and_login(client, email=email, role=role)
    assert client.get("/admin/moderation-history").status_code == 403


def test_admin_sees_every_kind_of_action(admin_client, history_store):
    resp = admin_client.get("/admin/moderation-history")
    assert resp.status_code == 200
    assert b"30 actions found" in resp.data
    for label in (b"Approved employer", b"Rejected employer", b"Hid listing",
                  b"Dismissed report", b"Suspended account", b"Reactivated account"):
        assert label in resp.data
    assert b"Page 1 of 2" in resp.data and b"Laila Hassan" in resp.data


def test_admin_can_filter_and_page(admin_client, history_store):
    resp = admin_client.get("/admin/moderation-history?action=suspend")
    assert b"5 actions found" in resp.data and b"Reactivated account</span>" not in resp.data
    page_two = admin_client.get("/admin/moderation-history?page=2")
    assert b"Page 2 of 2" in page_two.data and b"Previous" in page_two.data


def test_bad_filter_shows_error_and_is_ignored(admin_client, history_store):
    resp = admin_client.get("/admin/moderation-history?action=drop_tables&from=2026-13-01")
    assert resp.status_code == 400
    assert b"Choose an action type from the list" in resp.data
    assert b"must be a real date" in resp.data
    assert history_store["calls"][-1] == {}


def test_empty_history(admin_client, history_store):
    history_store["actions"].clear()
    resp = admin_client.get("/admin/moderation-history")
    assert b"No moderation actions found" in resp.data


def test_admin_nav_has_history_link(admin_client, history_store):
    page = admin_client.get("/admin/moderation-history").data
    assert b'href="/admin/moderation-history"' in page
