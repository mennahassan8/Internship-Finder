# Test Coverage (bonus) — Rozina

## How it runs

CI (`.github/workflows/ci.yml`, job **Tests and coverage**) on every push and pull request:

1. Starts a **MySQL 8 service** container.
2. Builds the isolated test database `icp_test_db` from `schema.sql` and `seed.sql` (`python src/database/test_db.py`).
3. Runs the whole suite with `pytest-cov` over **controllers and repositories**:
   `pytest --cov=src/app/controllers --cov=src/app/repositories --cov-fail-under=80`
4. **Fails the build if coverage is below 80%.**
5. Uploads the HTML report as the `coverage-report` artifact (download it from the run's Summary page).

`REQUIRE_MYSQL=1` is set in CI, so the real-database tests cannot be skipped silently: if MySQL is not reachable they fail instead of skipping.

Run it locally:

```powershell
python src/database/test_db.py
pytest --cov=src/app/controllers --cov=src/app/repositories --cov-report=html:coverage-html --cov-fail-under=80
```

## Result

**83.55% (shown as 84%)** — 1,891 statements, 311 missed — 542 tests passed.

![Coverage report](coverage-report.png)

| Area | Coverage |
|---|---|
| Controllers (all 19) | every controller 77–100%; 12 of them 95% or more |
| Repositories I added (user, student profile, notification) | 100% |
| Moderation action repository (with FR-34 history queries) | 100% |
| Base repository | 92% |

## Where coverage is lowest

`application_repository.py` (36%), `cv_repository.py` (23%) and `interview_repository.py` (17%). Most of their routes are tested through in-memory fakes that replace the repository methods, so the SQL inside them is not executed. Real-database tests for apply / CV upload / interview flows would raise these; they belong to the owners of those features.

## Kinds of tests counted

- **Unit tests with fakes** (`tests/conftest.py`): fast route and rule tests, no database.
- **Repository tests with a fake connection**: check SQL text, parameters, commit and rollback.
- **Real MySQL tests** (`tests/test_test_database.py`): factory + isolated database, Singleton connection count, my three repositories, FR-30 and FR-34 end to end.
