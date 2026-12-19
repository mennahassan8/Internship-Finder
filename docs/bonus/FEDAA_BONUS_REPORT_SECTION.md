## Why we used the Repository pattern

We moved SQL out of models and controllers so each table has one owner for queries. Controllers keep request checks and view choices; repositories return domain objects or small display bundles. This makes the FR-32 dashboard easier to test because the service can receive a repository fake, and it keeps the employer filter in one parameterized query.

## How we applied it

- `BaseRepository` accepts `db=None`, a connection object, or a provider callable. By default it resolves `app.db.get_db()` at call time, so Flask's per-request connection still works.
- Every query uses `%s` placeholders and a params tuple. Writes go through `_execute(..., commit=False)` when a service owns the transaction; the service then calls `commit()` once or `rollback()` once on failure.
- `src/app/repositories/README.md` fixes the naming and return-type conventions: one `<entity>_repository.py` per table, `<Entity>Repository` classes, and no raw rows returned to controllers.
- Our four repositories are `EmployerProfileRepository`, `OpportunityRepository`, `ReportRepository` and `ModerationActionRepository`. Controllers call these repositories directly for the moved storage paths; one legacy `listing.publish()` call remains in `opportunity_controller.py`.
- `moderation_service` binds the three repositories to one connection and owns one transaction for hide-listing and dismiss-report. `ApplicationWithdrawalService` uses `ApplicationRepository` to lock the owned row, block scheduled-interview or terminal-state withdrawals, write history, notify, and commit once. `SearchRepository` wraps the existing public-search helpers for controller use.
- FR-32 flow: `GET /employer/dashboard` -> `EmployerProfileRepository.get_by_user_id()` -> `get_employer_dashboard_stats()` -> `OpportunityRepository.count_applications_per_listing()` and `count_applications_by_status()` -> `employer/dashboard.html`.

## Trade-offs

- We added files and one extra call layer; a simple read now passes through controller, service and repository.
- Temporary zero-SQL shims marked `TODO(bonus)` still exist in `EmployerProfile`, `Opportunity`, `Report` and `ModerationAction` for old callers.
- `tests/conftest.py` mirrors model fakes onto repository methods so older tests keep working during the move.
- Fake-connection tests check SQL text, parameters and commit/rollback but do not run real SQL; CI starts MySQL 8 and builds `icp_test_db`.
- `OpportunitySearchRepository` and `SavedOpportunityRepository` still do not extend `BaseRepository`; `SearchRepository` wraps the search helpers without changing their SQL.

## Evidence

- On our branch, `bonus/repository-pattern` after FR-32, the suite reported 459 passed, 1 skipped.
- Coverage for our controllers was 84% to 94%, for our repositories 95% to 100%, and for `employer_dashboard_service` 100%.
- We recorded 542 tests passing with 83.55% coverage in the team run (1,891 statements, 311 missed).
- CI says "Run tests with coverage (80% minimum)" and uses `--cov-fail-under=80`; the build fails below 80%.
