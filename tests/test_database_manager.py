import threading

import pytest

import app.db as db_module
from app import create_app
from app.db import DatabaseManager, DatabaseNotConfigured, get_db
from app.repositories.base_repository import BaseRepository


class FakeConnection:
    def __init__(self, **settings):
        self.settings = settings
        self.closed = False

    def close(self):
        self.closed = True


@pytest.fixture
def fake_connect(monkeypatch):
    made = []

    def connect(**settings):
        conn = FakeConnection(**settings)
        made.append(conn)
        return conn

    monkeypatch.setattr(db_module.pymysql, "connect", connect)
    return made


def test_manager_is_a_singleton():
    assert DatabaseManager() is DatabaseManager()
    assert DatabaseManager.instance() is DatabaseManager()


def test_singleton_is_thread_safe(monkeypatch):
    monkeypatch.setattr(DatabaseManager, "_instance", None)
    seen = []
    barrier = threading.Barrier(8)

    def grab():
        barrier.wait()
        seen.append(DatabaseManager.instance())

    threads = [threading.Thread(target=grab) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert len({id(item) for item in seen}) == 1


def test_create_app_registers_the_manager():
    app = create_app("testing")
    assert app.extensions["db_manager"] is DatabaseManager.instance()
    assert DatabaseManager.instance().is_configured(app)


def test_each_app_keeps_its_own_database_settings():
    testing, development = create_app("testing"), create_app("development")
    manager = DatabaseManager.instance()
    assert manager.database_name(testing) == "icp_test_db"
    assert manager.database_name(development) == "icp_db"


def test_one_connection_per_request_and_closed_after(fake_connect):
    app = create_app("testing")
    manager = DatabaseManager.instance()
    before = manager.stats
    with app.app_context():
        first, second = get_db(), get_db()
        assert first is second
        assert first.settings["database"] == "icp_test_db"
    assert len(fake_connect) == 1
    assert fake_connect[0].closed is True
    after = manager.stats
    assert after["opened"] - before["opened"] == 1
    assert after["closed"] - before["closed"] == 1


def test_separate_requests_get_separate_connections(fake_connect):
    app = create_app("testing")
    for _ in range(2):
        with app.app_context():
            get_db()
    assert len(fake_connect) == 2
    assert all(conn.closed for conn in fake_connect)


def test_repositories_use_the_manager_by_default(fake_connect):
    app = create_app("testing")
    with app.app_context():
        assert BaseRepository().db is get_db()
    assert len(fake_connect) == 1


def test_unregistered_app_is_refused():
    from flask import Flask

    other = Flask("other")
    with other.app_context():
        with pytest.raises(DatabaseNotConfigured):
            get_db()


def test_connect_outside_app_context_needs_an_app():
    with pytest.raises(DatabaseNotConfigured):
        DatabaseManager.instance().connect()


def test_missing_settings_are_reported():
    from flask import Flask

    broken = Flask("broken")
    with pytest.raises(DatabaseNotConfigured, match="DB_HOST"):
        DatabaseManager.instance().init_app(broken)


def test_no_connection_opened_when_request_does_not_need_one(fake_connect):
    app = create_app("testing")
    with app.app_context():
        pass
    assert fake_connect == []
