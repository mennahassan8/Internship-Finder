# 1B Application Factory (Rozina)

## What it is

`create_app(config_name)` in `src/app/__init__.py` builds a new Flask app each time it is called. The name picks one of three config classes in `src/app/config.py`:

| Name | Class | Used by | Key settings |
|---|---|---|---|
| `development` (default) | `DevelopmentConfig` | `python src/run.py` on a laptop | `DEBUG=True`, database `icp_db` |
| `testing` | `TestingConfig` | pytest and CI | `TESTING=True`, CSRF off, **database `icp_test_db`**, fixed test secret, temp upload folder |
| `production` | `ProductionConfig` | Docker / gunicorn | `DEBUG=False`, refuses to start without a real `SECRET_KEY`, optional `SESSION_COOKIE_SECURE=true` |

How the name is chosen: the argument (`create_app("testing")`) wins; otherwise the `APP_CONFIG` environment variable; otherwise `development`. An unknown name raises `ValueError`.

All three share the base `Config` (DB settings, session cookie rules, upload limits), so a setting is written once and each environment only overrides what differs.

## Isolated test database

- `TestingConfig.DB_NAME` is `icp_test_db` (override with `TEST_DB_NAME`).
- Safety checks: the Testing config refuses any database name without `test` in it, and refuses the main database name. `reset_test_database()` also refuses `icp_db`. So tests can never wipe real data.
- `python src/database/test_db.py` drops and rebuilds `icp_test_db` from the same `schema.sql` and `seed.sql` the real app uses, so tests run against the real structure (tables, foreign keys, FULLTEXT index).
- CI starts a MySQL 8 service, builds the test database, then runs pytest. Tests that need MySQL skip automatically on a laptop without it.

## Commands

```powershell
python src/run.py                                   # development
$env:APP_CONFIG="production"; $env:SECRET_KEY="..." # production settings
python src/database/test_db.py                      # build icp_test_db
pytest                                              # testing config
```

Docker sets `APP_CONFIG=production` in both the Dockerfile and docker-compose.

## Why (justification)

- **Different settings per environment without editing code**: debug and CSRF-off can never leak into production by accident.
- **Tests get a fresh app each time**: one test changing `app.config` cannot affect another (`test_each_app_is_independent`).
- **Tests cannot touch real data**: the test database is separate and guarded by name checks.
- **Fail fast**: production with the default secret key refuses to start instead of running insecurely.

## Trade-offs

- One more level of indirection: to know a setting you look at the base class and the chosen subclass.
- Config values are read from environment variables when `config.py` is imported, so changing an env var after start-up has no effect until restart.
- Rebuilding the test database takes a few seconds, so it runs once per CI job, not per test; tests that write data must not depend on each other's rows.
- The in-memory fakes used by most unit tests are still useful for speed; the real-MySQL tests cover what fakes cannot (SQL, indexes, constraints).

## Tests

`tests/test_app_factory.py` (13 tests): each config's settings, production secret check, unknown name, `APP_CONFIG`, test-database guard, same blueprints in every config, app independence, SQL splitter.
`tests/test_test_database.py` (3 tests, real MySQL): schema and seed loaded, writes go only to `icp_test_db`, keyword search works on a fresh database.
