# Phase 5 — Listing Lifecycle, Reporting & Moderation, Database Consolidation, NFR-03 and Input Validation (Fedaa)

Branch: `feature/moderation-and-schema` → targets integration branch (do **not** merge to `main` without team review)

## Summary

This branch completes Fedaa's Phase 5 scope on top of the Phase 5 work started earlier on the same branch:

- **FR-12 / FR-13** — employer listing lifecycle: close and archive with consistent rules across the Apply button, submission validation, student browse list, employer manager and public details.
- **FR-27 / FR-28** — listing reporting for signed-in users and an admin moderation queue with atomic Hide / Dismiss actions, audit logging through the existing `moderation_actions` table and employer notification through the existing notification system.
- **Database & configuration** — one consolidated idempotent `schema.sql` (12 tables, all statuses including `hidden`, Phase 4 columns), consolidated idempotent `seed.sql`, idempotent migration `004_reports_and_report_fk.sql`, and `.env.example` matching Docker/CI.
- **NFR-03** — responsive fixes on the search/explore page and navigation, plus an automated Playwright layout check with saved screenshot evidence and a blank manual usability test sheet ready for real testers.
- **Phase 4 input validation** — earlier work on this branch retained and re-verified.

All changes are local commits on `feature/moderation-and-schema`. Nothing was pushed; no PR was opened or merged by the implementer.

## What was already on the branch vs. what this continuation added/fixed

**Already implemented earlier on this branch (preserved, verified, committed as-is):**
- `reports` table, `moderation_actions.report_id` FK, migration 004, transactional hooks in models (`db=`/`commit=`), report blueprint/routes/templates, moderation blueprint/routes/templates, `moderation_service.py`, consolidated schema/seed, `.env.example`, `tests/test_moderation.py`, `tests/test_schema_seed_smoke.py`, lifecycle refinements and tests, Phase 4 validation and `docs/input-validation.md`, `docs/phase5-fedaa-notes.md` handoff assessment.

**Added or changed in this continuation:**
1. **Bug fix — `Report.find_detail()` duplicate-column aliasing** (`src/app/models/report.py`). The detail query selected `r.status` and `o.status` (and `created_at`) without aliases. With PyMySQL's `DictCursor` the second `status` overwrote nothing but was dropped, so the opportunity object got the **report** status (`open`) instead of its own (`published`). The moderation detail page therefore showed a wrong listing badge and hid the "View public listing" link. Every report/opportunity column is now explicitly aliased (`report_status`, `opp_status`, …).
2. **Regression test for the bug** in `tests/test_schema_seed_smoke.py` (live block) and a dedicated check in the live verification script.
3. **NFR-03 work**:
   - preserved and committed the previously uncommitted search/explore redesign (`src/app/views/opportunities/index.html` and its CSS additions);
   - fixed desktop `.nav-logout` tap target from 37 px to ≥ 44 px (`src/app/static/css/style.css`);
   - added `tests/nfr03_layout_check.py` (Playwright against the real Flask app + a throwaway seeded MySQL database);
   - generated real evidence under `docs/testing-evidence/nfr03/` (24 screenshots, `layout-results.json`, `layout-results.md`);
   - added blank usability test kit `docs/testing-evidence/nfr03/usability-test-sheet.md` (tester results intentionally left blank — no real testers have run it yet).
4. **Live MySQL end-to-end verification**: `docs/testing-evidence/phase5_live_verify.py` + output `docs/testing-evidence/phase5-live-results.txt` (55/55 checks passed).
5. **Documentation**: `docs/report/fedaa-sections.md`, `docs/report/fedaa-sections.docx` (generated with python-docx, includes the actual NFR-03 screenshots), this PR description, and an updated continuation/handoff section in `docs/phase5-fedaa-notes.md`.

## FR-12 / FR-13 — Close and Archive

- **Close** (`POST /employer/listings/<id>/close`): owner-only (non-owner → 404), `published` → `closed` only. Closed listings remain publicly viewable with a "Closed" badge and a disabled Apply control. New applications are blocked in `Application.validate_submission()` with the same message surfaced on the detail page. Existing applications are untouched.
- **Deadline consistency**: `Opportunity.is_open()` (status `published` AND deadline not past) is the single predicate used by the Apply button, submission validation and student browse query, matching the SQL `deadline >= CURDATE()` filter.
- **Archive** (`POST /employer/listings/<id>/archive`): owner-only; only `draft` or `closed`; `published` gets "Close this published listing first before archiving it."; `hidden` is refused. Archived listings disappear from public search/details/student browse, are listed in the new `?tab=archived` Archived tab, and keep their applications.
- **UI**: Active / Archived tabs with counts, per-status allowed actions, client confirmation dialog for Close, no Close button on non-published rows.

## FR-27 / FR-28 — Reporting and Moderation

**FR-27**
- `GET/POST /opportunities/<id>/report`, `@login_required` (guests redirected to login).
- Only publicly visible listings (`published`, `closed`); owner self-report refused; duplicate open report by the same user refused.
- Reason allow-list exactly: `suspicious_scam` (Suspicious or scam), `misleading_information` (Misleading information), `inappropriate_content` (Inappropriate content), `discriminatory` (Discriminatory), `other` (Other). Optional description validated (10–1000 chars, ≥ 2 words, plain text). Forged reasons return HTTP 400 server-side and insert nothing.
- Stored with status `open`; confirmation flash shown; report appears in the admin queue.

**FR-28**
- `/admin/reports` queue (open reports newest first: title, employer, reason, reporter, date), `/admin/reports/<id>` detail, `/admin/reports/<id>/hide`, `/admin/reports/<id>/dismiss`; all `@role_required("admin")` (non-admin → 403).
- Reported listings stay visible while a report is open.
- **Hide** (`moderation_service.hide_reported_listing`): in one transaction on the request connection — report → `actioned` with `resolved_at`, other open reports on the same listing → `actioned`, listing → `hidden`, `ModerationAction.record(admin_id, "hide_listing", opportunity_id=..., report_id=..., action_note=...)`, `notify(employer_user_id, "listing_hidden", message)`. Any failure rolls back everything. Hidden listings disappear publicly; the employer sees Hidden with an explanation and cannot edit/publish/close/archive; one `listing_hidden` notification is sent to the employer's *user* id.
- **Dismiss** (`moderation_service.dismiss_report`): report → `dismissed` with `resolved_at`, listing unchanged, `ModerationAction.record(admin_id, "dismiss_report", opportunity_id=..., report_id=..., action_note=...)`, leaves the queue.
- Admin note optional, ≤ 500 chars, plain text; invalid note → HTTP 400. A resolved report cannot be acted on again (conditional `WHERE status='open'` update).
- Multiple open reports on the same listing: acting on one resolves all others on that listing in the same transaction; the remaining queue stays accurate.

## Integration with Rozina's work (no duplicate systems)

- **Notifications (FR-25/26)**: reused `notify()` / `Notification.create()` / `Notification` pages. Added a `listing_hidden` type label. No new notification table or system.
- **Moderation audit (FR-08/29)**: reused `ModerationAction.record()` and the existing table; added FK `fk_moderation_report` in migration 004 (nullable, so existing account-level action rows are unaffected).
- **Auth/session**: reused `login_required`, `role_required`, CSRF, password hashing.
- Small optional keyword arguments (`db=None, commit=True`) were added to `ModerationAction.record`, `Notification.create`, `notify` and `Opportunity.set_status` so these helpers can join the moderation transaction. Existing call sites are unchanged.

## Database / migration / configuration

- `src/database/schema.sql`: consolidated, idempotent, FK-safe order, 12 tables (users, student_profiles, employer_profiles, opportunities, cvs, applications, application_status_history, interviews, saved_opportunities, notifications, reports, moderation_actions), InnoDB, utf8mb4 (utf8mb4_unicode_ci), indexes, `hidden` status, Phase 4 `city`/`country`/`organization_type`.
- `src/database/migrations/004_reports_and_report_fk.sql`: idempotent (safe to run repeatedly), no duplicate constraints; existing databases should run migration 004 (after 003 if Phase 4 columns are missing).
- `src/database/seed.sql`: single idempotent seed replacing the removed `seed_employer.sql` and `seed_cv_applications.sql`. Accounts include `admin@icp.edu`, `maya@university.edu`, `laila@university.edu`, `hr@brightworks.com`, `jobs@niletech.com`, `omar@university.edu` (+ `sara@example.com` and two moderation-state employer accounts); all passwords are Werkzeug-scrypt hashes of `Password123`. Covers all listing statuses (published incl. one expired, closed, archived, hidden, draft), applications, status history, interview, saved opportunities, notifications, 4 reports (2 open, 1 dismissed, 1 actioned), 6 moderation actions.
- `.env.example`: documents `SECRET_KEY`, `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME`, optional `UPLOAD_FOLDER`, with placeholders and comments matching Docker/CI. `.env` remains ignored; `.env.example` is tracked.

## Actual test results

| Check | Command | Result |
|---|---|---|
| Full test suite | `.venv\Scripts\python -m pytest -q` | **310 passed, 1 skipped** (311 collected; skip = live MySQL smoke gated by `RUN_MYSQL_SMOKE=1`) |
| Live MySQL smoke | `RUN_MYSQL_SMOKE=1 .venv\Scripts\python -m pytest tests/test_schema_seed_smoke.py -q` | **2 passed** (MySQL 8.0.46, throwaway DB) |
| End-to-end live workflow | `.venv\Scripts\python docs/testing-evidence/phase5_live_verify.py` | **55 passed, 0 failed** (fresh throwaway DB; schema/seed/migration idempotency, hashes, FK, guest/student/employer/admin flows, full report→hide→dismiss→close→archive workflow, applications preserved) |
| NFR-03 layout check | `.venv\Scripts\python tests/nfr03_layout_check.py` | **18/18 page checks passed** (9 pages × 360×740 & 1280×800), **3/3 mobile interactions passed**, **0 interactive controls < 40 px** at both viewports |
| Manual usability test | `docs/testing-evidence/nfr03/usability-test-sheet.md` | **Pending** — tester results intentionally blank |

Test-file breakdown (collection): nfr02_security 86, employer_opportunities 57, auth 29, integration 25, input_validation 20, admin 20, moderation 19, security 14, notifications 14, cv_applications 13, student_profile 12, schema_seed_smoke 2.

## NFR-03 details

- Preserved the earlier uncommitted search/explore redesign (`index.html` + CSS) and verified it at both viewports.
- `.nav-logout` raised to a 44 px minimum tap target.
- `tests/nfr03_layout_check.py` builds a throwaway DB from `schema.sql` + `seed.sql`, starts the real Flask app, logs in as student/employer/admin with CSRF, blocks Google Fonts requests, checks `document.documentElement.scrollWidth <= window.innerWidth`, scans for overflowing elements and small controls, saves full-page screenshots, and writes JSON + Markdown results.
- Screenshots: 9 pages × 2 viewports plus 3 mobile interaction captures in `docs/testing-evidence/nfr03/screenshots/`.
- Usability test kit: 4 testers, 3 scenarios (search, application submission, listing publishing), 360×740 and 1280×800, unaided completion/time/problems, pass criterion ≥ 3/4 per task. Results left blank.

## Known limitations

- Manual usability testing with 4 real testers has not been performed yet; no pass/fail is claimed for it.
- Automated browser checks use headless Chromium only (no Firefox/Safari); visual polish, contrast and screen-reader behaviour are not judged automatically.
- The live MySQL checks require a local MySQL server and are opt-in (`RUN_MYSQL_SMOKE=1`) or run as standalone scripts; unit tests use in-memory stand-ins.
- Existing local `icp_db` databases created before Phase 5 lack `reports`/`moderation_actions`/`notifications` or migration 004 objects until the updated schema or migration 004 is applied (with the migration applied to an existing DB; a fresh DB simply uses the consolidated schema + seed).
- Reporting a closed listing is allowed (it is still publicly visible); hidden listings cannot be reported.
- `README.md` still references removed seed files (see teammate updates below).

## Run and test instructions (PowerShell)

```powershell
cd D:\CSAI203ProjectSW\Internship-Finder
.\.venv\Scripts\Activate.ps1

# Unit/integration tests (no DB needed)
python -m pytest -q

# Live MySQL checks (local MySQL running; credentials via .env)
$env:RUN_MYSQL_SMOKE = "1"
python -m pytest tests/test_schema_seed_smoke.py -q
Remove-Item Env:RUN_MYSQL_SMOKE
python docs/testing-evidence/phase5_live_verify.py

# Responsive automated check (creates throwaway DB, needs Playwright Chromium installed)
python tests/nfr03_layout_check.py
```

Fresh database setup: run `src/database/schema.sql` then `src/database/seed.sql`; for an existing database run `src/database/migrations/003_employer_profile_city_country_type.sql` (if not already) and `src/database/migrations/004_reports_and_report_fk.sql`.

## Dependencies and required teammate updates

- **Menna (README owner) — README update required:** the Database Setup section still tells users to run the removed `seed_employer.sql` and `seed_cv_applications.sql`. Replace with: run `schema.sql` and `seed.sql` only; note migration `004_reports_and_report_fk.sql` for existing databases; mention the new `reports` and `moderation_actions` tables and `hidden` listing status; demo password `Password123` for all seeded accounts including `admin@icp.edu`. `deployment/SETUP.md` is already consistent. README was not edited by Fedaa.
- **Rozina:** no action required for compatibility — `Notification`, `notify`, `ModerationAction.record` gained optional keyword arguments only. Please keep the `listing_hidden` type label in `Notification` and `hide_listing` / `dismiss_report` action names if extending the audit views.
- **Everyone:** pull `feature/moderation-and-schema`, run migration 003/004 on existing local databases (or recreate from `schema.sql` + `seed.sql`), and be aware that `.env.example` is the reference for environment variables.

## Checklist

- [x] `.gitignore` keeps `.env`, `.venv`, uploads, credentials out of git
- [x] No conflict markers
- [x] `python -m pytest -q` green (310 passed, 1 skipped)
- [x] Live MySQL verification green (55/55; smoke 2/2 with `RUN_MYSQL_SMOKE=1`)
- [x] NFR-03 automated evidence saved with real screenshots
- [x] Manual usability test sheet prepared with tester results left blank
- [x] Report sections (md + docx) generated
- [ ] Manual usability sessions (4 testers) — pending, do not fill results until conducted
- [ ] README update by Menna
- [ ] PR creation / review / merge — left to the team; not pushed by implementer
