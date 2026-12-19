# 1D Singleton DB Manager (Rozina)

## What it is

`DatabaseManager` in `src/app/db.py` is the **only** object in the app that knows how to open a MySQL connection. However many times you write `DatabaseManager()` or `DatabaseManager.instance()`, you get the same object.

```python
manager = DatabaseManager.instance()   # always the same object
manager.init_app(app)                  # done once inside create_app()
conn = manager.get_connection()        # what get_db() calls
```

How the single instance is guaranteed: `__new__` checks `_instance`; if it is empty it takes a lock, checks again (double-checked locking) and creates the object once. Two threads starting at the same moment still get one manager (`test_singleton_is_thread_safe`).

## What it owns

| Responsibility | How |
|---|---|
| Connection settings | `init_app(app)` reads `DB_HOST/PORT/USER/PASSWORD/NAME` from the app's config (Development, Testing or Production from 1B). Settings are kept per app, so a testing app uses `icp_test_db` while a development app uses `icp_db`. |
| Per-request connection | `get_connection()` opens one connection the first time a request needs it and stores it on Flask `g`; every repository in that request reuses it. |
| Closing | registered as `teardown_appcontext`, so the connection is closed at the end of every request, even after an error. |
| Counting | `stats` reports how many connections were opened and closed (used by the tests to prove one connection per request). |

`get_db()` and `close_db()` still exist and simply call the manager, so the team's models and repositories did not need to change. `BaseRepository` uses the manager by default.

## Why one manager but not one connection

A PyMySQL connection is **not thread-safe**: gunicorn runs several workers/threads, and two requests sharing one connection could mix up their queries and transactions. So the Singleton is the *manager* (one place for settings and rules), and each request still gets its own connection.

## Justification

- One place to change how the app connects (driver, timeouts, pool later) instead of every model building its own connection.
- Configuration comes from the chosen config class, so tests can never connect to the real database by accident.
- Connections are always closed, and only opened when a request actually needs the database (`test_no_connection_opened_when_request_does_not_need_one`).

## Trade-offs

- A Singleton is global state: tests must be careful, so the class offers `reset_instance()` and keeps settings per app instead of one shared value.
- It hides a dependency (code calls `get_db()` instead of receiving a connection). `BaseRepository(db=...)` still lets a service or test pass a connection explicitly.
- It is not a connection pool. Each request opens and closes a connection; a pool could be added inside the manager later without changing callers.

## Tests

`tests/test_database_manager.py` (11 tests): same instance, thread safety, registered by `create_app`, separate settings per app, one connection per request, closed after the request, new connection per request, repositories use it, unregistered app refused, missing settings reported, no connection when not needed.
`tests/test_test_database.py::test_one_real_connection_per_request`: against real MySQL, a search request opens and closes exactly one connection.
