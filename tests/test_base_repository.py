"""Unit tests for the shared BaseRepository helpers (no real database)."""

import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from app.repositories.base_repository import BaseRepository  # noqa: E402


class FakeCursor:
    """Minimal DB-API cursor that records every call."""

    def __init__(self, *, rows=None, one=None, lastrowid=7, rowcount=1, error=None):
        self.rows = rows or []
        self.one = one
        self.lastrowid = lastrowid
        self.rowcount = rowcount
        self.error = error
        self.calls = []
        self.closed = False

    def execute(self, sql, params):
        self.calls.append((sql, tuple(params)))
        if self.error is not None:
            raise self.error

    def fetchone(self):
        return self.one

    def fetchall(self):
        return self.rows

    def close(self):
        self.closed = True


class FakeConnection:
    """Minimal connection: one cursor per call, commits/rollbacks counted."""

    def __init__(self, *, rows=None, one=None, rowcount=1, cursor_error=None,
                 rollback_error=None, commit_error=None):
        self.rows = rows or []
        self.one = one
        self.rowcount = rowcount
        self.cursor_error = cursor_error
        self.rollback_error = rollback_error
        self.commit_error = commit_error
        self.cursors = []
        self.commits = 0
        self.rollbacks = 0

    def cursor(self):
        cursor = FakeCursor(
            rows=self.rows, one=self.one, rowcount=self.rowcount,
            error=self.cursor_error,
        )
        self.cursors.append(cursor)
        return cursor

    def commit(self):
        if self.commit_error is not None:
            raise self.commit_error
        self.commits += 1

    def rollback(self):
        if self.rollback_error is not None:
            raise self.rollback_error
        self.rollbacks += 1


class ExampleModel:
    """Tiny domain object used to check row -> model conversion."""

    def __init__(self, item_id, name):
        self.item_id = item_id
        self.name = name


def test_execute_is_parameterized_commits_and_returns_result():
    conn = FakeConnection()
    repo = BaseRepository(conn)

    result = repo._execute(
        "INSERT INTO things (name) VALUES (%s)", ("first",)
    )

    assert (result.lastrowid, result.rowcount) == (7, 1)
    assert conn.cursors[0].calls == [
        ("INSERT INTO things (name) VALUES (%s)", ("first",))
    ]
    assert conn.commits == 1
    assert conn.rollbacks == 0
    assert conn.cursors[0].closed is True


def test_execute_with_commit_false_leaves_transaction_to_service():
    conn = FakeConnection()
    repo = BaseRepository(conn)

    repo._execute("UPDATE things SET name = %s", ("second",), commit=False)

    assert conn.commits == 0
    assert conn.rollbacks == 0


def test_execute_rolls_back_and_reraises_on_error():
    boom = RuntimeError("database unavailable")
    conn = FakeConnection(cursor_error=boom)
    repo = BaseRepository(conn)

    with pytest.raises(RuntimeError, match="database unavailable"):
        repo._execute("DELETE FROM things WHERE item_id = %s", (1,))

    assert conn.rollbacks == 1
    assert conn.commits == 0
    assert conn.cursors[0].closed is True


def test_rollback_failure_does_not_hide_original_error():
    conn = FakeConnection(
        cursor_error=RuntimeError("original"), rollback_error=RuntimeError("rollback")
    )
    repo = BaseRepository(conn)

    with pytest.raises(RuntimeError, match="original"):
        repo._execute("DELETE FROM things WHERE item_id = %s", (1,))


def test_fetch_one_returns_dict_or_none_without_commit():
    conn = FakeConnection(one={"item_id": 3, "name": "third"})
    repo = BaseRepository(conn)

    row = repo._fetch_one("SELECT * FROM things WHERE item_id = %s", (3,))

    assert row == {"item_id": 3, "name": "third"}
    assert conn.cursors[0].calls == [
        ("SELECT * FROM things WHERE item_id = %s", (3,))
    ]
    assert conn.commits == 0

    empty_repo = BaseRepository(FakeConnection(one=None))
    assert empty_repo._fetch_one("SELECT * FROM things WHERE item_id = %s", (9,)) is None


def test_fetch_all_returns_list_of_dicts():
    conn = FakeConnection(rows=[{"item_id": 1, "name": "a"},
                                {"item_id": 2, "name": "b"}])
    repo = BaseRepository(conn)

    rows = repo._fetch_all("SELECT * FROM things ORDER BY item_id")

    assert rows == [{"item_id": 1, "name": "a"}, {"item_id": 2, "name": "b"}]
    assert conn.cursors[0].calls == [("SELECT * FROM things ORDER BY item_id", ())]
    assert conn.commits == 0
    assert conn.cursors[0].closed is True


def test_connection_provider_is_called_for_each_operation():
    first = FakeConnection(one={"item_id": 1, "name": "a"})
    second = FakeConnection(one={"item_id": 2, "name": "b"})
    calls = []

    def provider():
        calls.append(1)
        return first if len(calls) == 1 else second

    repo = BaseRepository(provider)
    assert repo._fetch_one("SELECT 1")["item_id"] == 1
    assert repo._fetch_one("SELECT 2")["item_id"] == 2
    assert len(calls) == 2


def test_default_provider_is_resolved_lazily(monkeypatch):
    from app import db as db_module

    conn = FakeConnection(one={"item_id": 5, "name": "lazy"})
    monkeypatch.setattr(db_module, "get_db", lambda: conn)

    repo = BaseRepository()
    assert repo._fetch_one("SELECT * FROM things") == {"item_id": 5, "name": "lazy"}
    assert conn.cursors[0].closed is True


def test_build_helpers_return_domain_objects_not_rows():
    row = {"item_id": 4, "name": "model"}
    assert BaseRepository._build(ExampleModel, row).name == "model"
    assert BaseRepository._build(ExampleModel, None) is None

    models = BaseRepository._build_many(ExampleModel, [row, {"item_id": 5, "name": "x"}])
    assert [model.item_id for model in models] == [4, 5]
    assert all(isinstance(model, ExampleModel) for model in models)
