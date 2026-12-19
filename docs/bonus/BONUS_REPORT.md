# ICP Bonus Report – Team 05

**Project:** Internship & Career Portal (ICP) — CSAI 203, Fall 2026, Team 05\
**Members:** Nehal Sallam (202401945) · Fedaa Attia (202401718) · Rozina Ahmed Reda (202400970) · Menna Hassan (202400939)\
**Repository:** https://github.com/mennahassan8/Internship-Finder (branch `main`)

## 1. Summary

After the Phase 5 submission the team refactored the portal with four design patterns, added five new functional requirements, and raised automated testing to a measured, enforced coverage level.

| Bonus item | Result |
| --- | --- |
| 1A Blueprints by area | Done — controllers grouped into `public`, `student`, `employer`, `opportunities`, `admin` |
| 1B Application Factory | Done — `create_app(config_name)` with Development, Testing and Production configs and an isolated test database |
| 1C Repository pattern | Done — `BaseRepository` plus repositories for every table; SQL moved out of models and controllers |
| 1D Singleton (+ Strategy) | Done — Singleton `DatabaseManager`; Strategy pattern for recommendations |
| New FRs | FR-30 to FR-34 implemented, each with tests, FR text and an IEEE use case (UC-32 to UC-40) |
| Coverage | **83.55%** of controllers and repositories (minimum 80% enforced in CI) |
| Tests | **545 passed** on the final `main` |
| CI | **Green** on the final bonus commit (run #40 on `2b0d478`) |
| Branches | All four `bonus/` branches merged into `main` through pull requests #18–#21; no branch deleted |

All bonus work lives on `main`. Detailed write-ups by each member are in `docs/bonus/`.

## 2. Design patterns

### 2.1 Blueprints by feature area (1A) — Nehal

**What:** the flat `controllers/` folder was split into five packages, one per user area: `public/` (landing, auth, notifications, account), `student/`, `employer/`, `opportunities/` (search, details, reports) and `admin/`. Each controller is a Flask Blueprint with its own URL prefix, registered in one place (`controllers/__init__.py`).

**Why:** a reader finds a page by who uses it; each area’s role checks sit together; teammates editing different areas rarely touch the same file.

**Trade-offs:** imports became deeper (`from ...services import`), and moving files required one large rename that every open branch had to absorb.

### 2.2 Application Factory (1B) — Rozina

**What:** `create_app(config_name)` in `src/app/__init__.py` builds a new app for one of three config classes in `src/app/config.py`:

| Config | Used by | Key settings |
| --- | --- | --- |
| `DevelopmentConfig` (default) | `python src/run.py` | `DEBUG=True`, database `icp_db` |
| `TestingConfig` | pytest and CI | `TESTING=True`, CSRF off, isolated database `icp_test_db`, fixed test secret |
| `ProductionConfig` | Docker / gunicorn | `DEBUG=False`, refuses to start without a real `SECRET_KEY` |

The name comes from the argument, else the `APP_CONFIG` environment variable, else `development`. `python src/database/test_db.py` rebuilds `icp_test_db` from the real `schema.sql` and `seed.sql`; guards refuse any test database name without “test” in it, so tests can never wipe real data.

**Why:** settings differ per environment without editing code, debug and CSRF-off can never leak into production, each test gets a fresh app, and production fails fast if misconfigured.

**Trade-offs:** one more level of indirection to find a setting; config values are read at import time, so changing an environment variable needs a restart; rebuilding the test database takes a few seconds, so it runs once per CI job.

### 2.3 Repository pattern (1C) — Fedaa (lead) and every member

**What:** all SQL moved into `src/app/repositories/`. Fedaa’s `BaseRepository` gives every repository parameterized `_fetch_one`, `_fetch_all` and `_execute` helpers with commit / rollback handling and an optional shared connection (`db=`) so a service can run several repositories in one transaction. The conventions (one `<entity>_repository.py` per table, `<Entity>Repository` classes, return domain objects never raw rows) are in `src/app/repositories/README.md`.

| Member | Repositories |
| --- | --- |
| Fedaa | `BaseRepository`, EmployerProfile, Opportunity, Report, ModerationAction |
| Menna | CV, Application, ApplicationStatusHistory, Interview |
| Nehal | OpportunitySearch, SavedOpportunity |
| Rozina | User, StudentProfile, Notification |

**Why:** each table has one owner for its queries; controllers keep only request checks and view choices; repositories can be tested with a fake connection; SQL safety (parameters, owner checks) is reviewed in one place.

**Trade-offs:** more files and one extra call layer; temporary zero-SQL wrappers remain in some models for older callers; fake-connection tests do not execute real SQL (covered instead by the real-MySQL tests in CI).

### 2.4 Singleton DB manager (1D) — Rozina

**What:** `DatabaseManager` in `src/app/db.py` is the only object that opens MySQL connections. `__new__` with double-checked locking guarantees a single instance even when several threads start at once. `init_app(app)` stores each app’s connection settings; `get_connection()` opens one connection per request on Flask `g` and the teardown hook always closes it. `get_db()` still works and delegates to the manager.

**Why one manager but not one connection:** PyMySQL connections are not thread-safe, so sharing one across gunicorn workers would mix queries. The Singleton owns the *rules and settings*; each request still gets its own connection.

**Trade-offs:** a Singleton is global state (mitigated by per-app settings and `reset_instance()` for tests); it is not a connection pool, though one could be added inside it without changing callers.

### 2.5 Strategy pattern for recommendations — Nehal

**What:** FR-33 ranks opportunities through an interchangeable `RecommendationStrategy` (abstract `score(profile, opportunity)`), with `SkillMatchStrategy` and `ProfileMatchStrategy` (skills and interests). `OpportunityRecommender` receives the chosen strategy, filters out closed or already-applied listings, scores, sorts and returns the top 10.

**Why:** a new ranking rule is a new class, not an edit to the controller; each strategy is unit-tested on its own.

**Trade-offs:** two small classes where one `if` would work today; the student must understand the strategy choice in the UI.

## 3. New functional requirements

| FR | Requirement | Owner | Actor | Use case | Route | Tests |
| --- | --- | --- | --- | --- | --- | --- |
| **FR-30** | Change Password | Rozina | Student, Employer, Admin | UC-38 | `/account/password` | 18 in `test_change_password.py` + 1 real-MySQL test |
| **FR-31** | Withdraw Application | Menna | Student (employer notified) | UC-37 | `POST /student/applications/<id>/withdraw` | 4 in `test_cv_applications.py` + 2 in `test_application_repository_withdrawal.py` |
| **FR-32** | Employer Dashboard Statistics | Fedaa | Employer | UC-40 | `/employer/dashboard` | 9 in `test_employer_dashboard.py` |
| **FR-33** | Recommended Opportunities | Nehal | Student | UC-32, UC-33, UC-34 | `/student/recommendations` | 6 in `test_recommendations.py` |
| **FR-34** | View Moderation History | Rozina | Administrator | UC-39 | `/admin/moderation-history` | 20 in `test_moderation_history.py` + 1 real-MySQL test |

**FR-30 Change Password.** A signed-in user enters the current password, a new password and the confirmation. The current password must be correct, the new one must meet the registration strength rules and differ from the current one, and both entries must match. On success the hash is replaced, the session is renewed and the old password stops working. Password values are never echoed back.

**FR-31 Withdraw Application.** A student may withdraw their own application while it is `submitted`, `under_review` or `shortlisted` and no interview is scheduled. The status becomes `withdrawn`, a history entry is recorded and the employer is notified — all in one transaction. The application row is locked first so interview scheduling cannot race with withdrawal.

**FR-32 Employer Dashboard Statistics.** The employer sees total listings and total applications, every listing (any status) with its application count including 0, and a count for every application status, ordered by last update.

**FR-33 Recommended Opportunities.** Open, published listings ranked by relevance to the student’s skills, interests and program, with a selectable strategy (Skill match or Skills & interests), match percentage and matched skills; closed, expired and already-applied listings are excluded.

**FR-34 View Moderation History.** One read-only list of every administrator decision (employer approved / rejected, listing hidden, report dismissed, account suspended / reactivated), newest first, 20 per page, with filters for action type, administrator, date range and a search text. Invalid filters show an error and are ignored; non-admins get 403.

Full FR text and IEEE use case descriptions are in Section 5 and in `docs/bonus/` (Rozina: `ROZINA_SRS_V2_CONTRIBUTION.md`; Menna: `MENNA_SRS_V2_CONTRIBUTION.md`; Fedaa: `FEDAA_SRS_V2_FR-32.pdf`; Nehal: `docs/SRS_v2_Use_Cases_Nehal.md`).

## 4. Testing, coverage and CI

### 4.1 How the pipeline runs

`.github/workflows/ci.yml` runs on every push and pull request:

1. **Tests and coverage** — starts a MySQL 8 service, builds the isolated `icp_test_db` from `schema.sql` and `seed.sql`, then runs the whole suite with `pytest-cov` over **controllers and repositories** using `--cov-fail-under=80`, so **the build fails below 80%**. `REQUIRE_MYSQL=1` makes the real-database tests fail rather than skip if MySQL is unreachable. The HTML coverage report is uploaded as the `coverage-report` artifact.
2. **Docker build and verify** — runs only if the tests pass: builds the image, starts the app (production config) and MySQL with Docker Compose, and fails unless the home page and `/opportunities` return 200.

### 4.2 Results

| Measure | Result |
| --- | --- |
| Tests on final `main` | **545 passed**, 8 skipped |
| Coverage (controllers + repositories) | **83.55%** — 1,891 statements, 311 missed |
| Required minimum | 80% (enforced) |
| Repositories added in the bonus | mostly 95–100% |
| Lowest areas | `application_repository` 36%, `cv_repository` 23%, `interview_repository` 17% — their routes are mostly tested through in-memory fakes |

Kinds of tests: fast route and rule tests with in-memory fakes; repository tests with a fake connection (SQL text, parameters, commit / rollback); and real-MySQL tests that check the factory and isolated database, the Singleton’s one-connection-per-request, the repositories, FR-30 and FR-34 end to end.

![Coverage report: 83.55% across controllers and repositories](coverage-report.png)

### 4.3 CI green on the final bonus commits

Every merge of the four bonus pull requests into `main` passed CI (runs #34–#37), and the final commit `2b0d478` also passed (run #40).

![GitHub Actions on main: CI #34 to #37, one per bonus merge, all passed](ci-main-merges.png)

## 5. SRS v2 and Design v2 changes

### 5.1 SRS v2 — new use cases

SRS v1 defined FR-01 to FR-29 and UC-01 to UC-31. SRS v2 adds FR-30 to FR-34 and the use cases below, each written in the same IEEE template (ID, name, description, actors, preconditions, postconditions, main flow with alternative flows).

| Use case | Name | FR | Actors | Author |
| --- | --- | --- | --- | --- |
| UC-32 | View Recommended Opportunities | FR-33 | Student | Nehal |
| UC-33 | Select Recommendation Strategy (extends UC-32) | FR-33 | Student | Nehal |
| UC-34 | Score & Rank Opportunities (included by UC-32) | FR-33 | System | Nehal |
| UC-35 | Download Applicant CV | FR-21, NFR-05 | Employer | Nehal |
| UC-36 | Verify Employer Ownership | FR-21, NFR-02 | System | Nehal |
| UC-37 | Withdraw Application | FR-31 | Student; Employer notified | Menna |
| UC-38 | Change Password | FR-30 | Student, Employer, Administrator | Rozina |
| UC-39 | View Moderation History | FR-34 | Administrator | Rozina |
| UC-40 | View Employer Dashboard Statistics | FR-32 | Employer | Fedaa |

### 5.2 Use case diagrams

| Figure | Shows | File |
| --- | --- | --- |
| Figure 4 | Discovery, saved opportunities and recommendations (UC-32 to UC-34) | `docs/diagrams/uc_diagram_4_discovery_recommendations.svg` (Nehal) |
| Figure 5 | Employer applicant review and selection (UC-35, UC-36) | `docs/diagrams/uc_diagram_5_applicant_review_selection.svg` (Nehal) |
| Figure 6 | Student application withdrawal (UC-37) | `docs/diagrams/uc_diagram_6_application_withdrawal.svg` (Menna) |

UC-38 and UC-39 are described with a Mermaid diagram in `ROZINA_SRS_V2_CONTRIBUTION.md`; UC-40 in `FEDAA_SRS_V2_FR-32.pdf`.

### 5.3 Design v2

- **Updated class diagram** (Fedaa): `docs/bonus/FEDAA_DESIGN_V2_CLASS_DIAGRAM.pdf` and `.drawio`. It shows the controllers by blueprint area, the services, `BaseRepository` and every repository, the domain models, `create_app` with the three config classes, the Singleton `DatabaseManager`, and the recommendation strategies.
- **Withdrawal design** (Menna): `docs/bonus/MENNA_DESIGN_V2_CONTRIBUTION.md` — Figure 6, the UC-37 description, and the transaction and row-locking behaviour that stops interview scheduling from racing with a withdrawal.
- **New sequence diagram** (Menna): *to be added before submission — not yet in the repository.*

## 6. Branches, pull requests and merge history

Bonus work started only after the Phase 5 submission and stayed on `bonus/` branches until then. Each branch was built on top of the previous one, so the pull requests were merged in order with “Create a merge commit”. No branch was deleted.

| Order | Pull request | Branch | Content | CI on merge |
| --- | --- | --- | --- | --- |
| 1 | #18 | `bonus/repository-pattern` | Fedaa: BaseRepository, her repositories, FR-32, class diagram; Nehal: blueprints, Strategy, FR-33, her repositories | #34 green |
| 2 | #19 | `bonus/menna-bonus-tasks` | Menna: her repositories, FR-31 | #35 green |
| 3 | #20 | `bonus/rozina-bonus-tasks` | Rozina: app factory, Singleton, her repositories, FR-30, FR-34, CI coverage | #36 green |
| 4 | #21 | `fix/ta-test-bugs` | 8 fixes found by black-box testing of the running app (51 test cases) | #37 green |
| 5 | #22 | `fix/docker-docs` | Docker guide updated to the single `seed.sql` | #40 green |

Before merging, the full chain was simulated: all pull requests merged cleanly in this order and 545 tests passed on the result, whose code is the same as the final `main`.

**Fixes from black-box testing (#21):** employer notified when a student applies (FR-25); top menu no longer overflows on laptop screens; styled Save button on listing details; login ignores a `next` page belonging to another role; single password eye icon; “1 opportunity” wording; Publish disabled for pending employers; setup guides list only `schema.sql` and `seed.sql`.

## 7. Contributions by team member

| Member | Patterns | New FR | Documents | Other |
| --- | --- | --- | --- | --- |
| **Fedaa Attia** | 1C lead: `BaseRepository` and conventions; EmployerProfile, Opportunity, Report, ModerationAction repositories | FR-32 Employer Dashboard Statistics (UC-40) | Design v2 class diagram; FR-32 SRS text; bonus report section | Moderation service with one shared transaction |
| **Nehal Sallam** | 1A blueprints by area; Strategy pattern; OpportunitySearch and SavedOpportunity repositories | FR-33 Recommended Opportunities (UC-32 to UC-34) | SRS v2 use case diagrams (Figures 4 and 5) and UC-32 to UC-36 | Integration test fixtures |
| **Rozina Ahmed Reda** | 1B Application Factory and isolated test database; 1D Singleton `DatabaseManager`; User, StudentProfile, Notification repositories | FR-30 Change Password (UC-38); FR-34 View Moderation History (UC-39) | Pattern write-ups, coverage summary, FR-30 / FR-34 SRS text | CI with MySQL service and 80% coverage gate; black-box test of the full app and 8 fixes |
| **Menna Hassan** | CV, Application, ApplicationStatusHistory, Interview repositories | FR-31 Withdraw Application (UC-37) | Figure 6; withdrawal design; SRS v2 and Design v2 assembly; new sequence diagram | Repository owner: reviewed and merged all bonus pull requests |

### Source documents in the repository

- `docs/bonus/1B-application-factory.md`, `1C-repositories-rozina.md`, `1D-singleton-db-manager.md`, `COVERAGE.md`, `ROZINA_SRS_V2_CONTRIBUTION.md`
- `docs/bonus/FEDAA_BONUS_REPORT_SECTION.md`, `FEDAA_SRS_V2_FR-32.pdf`, `FEDAA_DESIGN_V2_CLASS_DIAGRAM.pdf`
- `docs/bonus/MENNA_SRS_V2_CONTRIBUTION.md`, `MENNA_DESIGN_V2_CONTRIBUTION.md`
- `docs/SRS_v2_Use_Cases_Nehal.md`, `docs/diagrams/`
- `src/app/repositories/README.md` (repository conventions)
