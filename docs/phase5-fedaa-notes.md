# Phase 5 – Fedaa notes (FR-07/09/10/11 validation + FR-12/13/27/28)

## 0. Repo inspection (baseline)
- Repo: `D:\CSAI203ProjectSW\Internship-Finder` (git repo, remote `origin` = https://github.com/mennahassan8/Internship-Finder.git). Branch `main` tracks `origin/main` at `bbd757c`.
- Stack: Python 3.11 (local), Flask 3.0.3, PyMySQL (raw SQL, DictCursor), Jinja templates, pytest 9.2.0. No `venv` in repo.
- Layout (MVC): `src/app/models/`, `src/app/controllers/` (blueprints), `src/app/views/` (Jinja), `src/app/static/css/`, `src/database/` (schema.sql, seeds, migrations), `tests/` (in-memory monkeypatched stand-ins, no live DB).
- Auth: session-based (`session["user_id"/"role"/"full_name"]`), `@login_required` / `@role_required(...)` in `services/auth_service.py`, CSRF token injected into forms via context processor + JS auto-insert; server checks POST/PUT/PATCH/DELETE. Passwords hashed with `werkzeug.security.generate_password_hash` (scrypt).
- DB access: `app/db.py` `get_db()` per-request PyMySQL connection (autocommit False); controllers/models call `db.commit()`.
- Employer/opportunity (my Phase 4 scope): `models/employer_profile.py`, `models/opportunity.py`, `controllers/employer_profile_controller.py`, `controllers/opportunity_controller.py`, views `employer/profile.html`, `employer/listing_editor.html`, `employer/listing_manager.html`, CSS `static/css/employer.css`.
- Baseline tests: pytest was not installed in the Python 3.11 environment initially (`pip show pytest` not found); installed `pytest==9.2.0` locally. (Baseline test run recorded below after install.)
- Rozina's `origin/feature/admin-accounts` contains `models/moderation_action.py` and an extended `src/database/schema.sql` adding `notifications` and `moderation_actions` tables (snake_case). `ModerationAction.record(admin_id, action_type, target_user_id=None, opportunity_id=None, report_id=None, action_note=None)` validates against ACTION_LABELS (`approve_employer,reject_employer,hide_listing,dismiss_report,suspend,reactivate`) and commits; `list_recent(action_types, limit=10)`.
- Existing schema uses `opportunities.type` as VARCHAR(30) (not ENUM) and `remote_status` ENUM('on_site','remote','hybrid'), `status` ENUM incl. hidden. `opportunities.employer_profile_id` FK. No `reports` table yet.

## Plan
- Part 1 (this branch `fix/employer-input-validation`): central `utils/validators.py` (trim/collapse/NFC/control-char strip, field-level validators, whitelist cleaners) + wire EmployerProfile/Opportunity models & controllers to it; tighten templates (HTML5 constraints, error display next to field, keep values); add DB-consistent constraints via migration notes (no column renames); add validator + route tests; add `docs/input-validation.md`. Commit locally. No push.
- Part 2 (branch `feature/moderation-and-schema` branched from updated main + merged Part 1): bring in Rozina ModerationAction/schema; implement FR-12/13/27/28 + Report model; extend schema.sql (reports + FK on moderation_actions) + consolidated seed + .env.example; NFR-03 checks; report sections. Commits per step. No push.

## Assumptions / design choices (running)
- Branch handling (Part 1): `feature/employer-opportunities` exists on origin but my scope files are already merged into `main` (main contains employer/opportunity modules). Per instructions "if already merged: create `fix/employer-input-validation` from an up-to-date `main`" — doing that.
- Validation style: server-side is authoritative; invalid input returns 400 with field errors and keeps entered values; nothing saved on error. Whitelist only known form fields (extra keys like `status`, `employer_id` ignored).
- Email rule (per prompt): local part must contain a letter (digits/._+- allowed) and not be digits-only; domain labels letters/digits/hyphens; TLD >=2 letters; no spaces, no consecutive dots; max 254; stored lowercase.
- Phone: optional; 7-15 digits after stripping formatting; allowed chars `+ space - ( ) digits`; stored normalized as trimmed original spacing collapsed (kept readable) but validated on digit count.
- Website: valid http/https URL with real host containing a dot, no spaces, max 255; reject javascript:/data:.
- Organization name: 2-100 chars, must contain at least one Unicode letter; allowed letters/digits/spaces/&.,'()-.
- Contact person name: not present in current employer form/model (no column). Not added to avoid schema/UI creep; documented as N/A.
- Industry: kept as free text but constrained to 2-60 chars, must contain a letter, allowed letters/spaces/&- (matches prompt "or ..." option) because existing DB/UI use a text input; select would require UX/data migration. Documented.
- Opportunity `type`: fixed set aligned to existing repo values (`internship, full_time, part_time, training, other`) which satisfy the "existing values" rule; rejected otherwise.
- Remote status: fixed set aligned to existing (`on_site, remote, hybrid`).
- Deadline: valid ISO date, not in past on create/edit (FR-10), in future for publish (FR-11), <= 2 years ahead. Past-deadline publish rejected.
- Required skills: 1-15 items when required, each 1-40 chars, allowed letters/digits/spaces/+ # . / -; trimmed, de-duped case-insensitively, empties rejected.
- DB constraints: will add a migration that tightens lengths/CHECKs where safe (MySQL 8) without renaming columns. Existing schema.sql updated consistently.
- Ownership: edit/publish/close/archive already restricted to owning employer_profile_id; kept and reinforced with integer ID validation.
- "Suspended/unapproved employer cannot publish" preserved (existing behavior) and not bypassable.
- Existing tests that submit now-invalid data (e.g. too-short/placeholder values) will be updated to use valid values; noted in test commit.

## Round 2 — input validation (registration, organization profile, listing editor)

### What changed
- `src/app/utils/constants.py` is now the single source of truth for limits, option lists, skill groups, stop/common-password lists, meaningful-text thresholds, and HTML5 mirror patterns. `validators.py` re-exports names so old imports keep working; controllers, models and templates read the same constants (templates via the app context processor `validation`).
- Registration (Rozina's module): only the name/email/password rules, shared password field, strength hint and their tests were touched. `User.clean_registration()` returns `(cleaned_without_password, errors, password)`; the password is never echoed/logged with form values. Both roles get the same rules. Login/session logic and hashing are unchanged; existing demo hashes (`Password123`) still authenticate. Student university-email domain behavior is not present in the code; no rule was added or loosened.
- Password field: reusable `auth/_password_field.html` macro with a real `<button type="button">`, inline SVG eye/eye-off, `aria-label` `Show password`/`Hide password`, `aria-pressed`, `aria-controls`, and a 44px hit area. `static/js/password_toggle.js` is vanilla JS and resets to hidden on load. Used on register (with guidance-only strength checklist) and login (no checklist).
- Organization profile: structured Industry dropdown + "Other (specify)" text, City + Country dropdowns, required Organization type, stricter organization name and description, strict website normalization. New nullable `city`, `country`, `organization_type` columns; existing `location` still stores `"<City>, <Country>"`. Legacy industry/country values stay selected and are accepted when unchanged. Organization type is shown as a badge.
- Listing editor: grouped skills picker with custom skill entry and repeated/hidden field support; eligibility dropdown keeps human-readable text; description uses the shared meaningful-text validator for drafts and publishes; instructions are optional but meaningful when present. Ownership/approval/publish checks were kept.
- Database: `src/database/migrations/003_employer_profile_city_country_type.sql` idempotently adds the three columns and backfills from `location` by splitting on the last comma. `schema.sql` and `seed_employer.sql` were updated consistently; seed descriptions/listings now satisfy the new rules and remain loadable.

### Assumptions / design choices
- Server validation is authoritative; HTML5/JS are usability mirrors only. Invalid POST returns 400 with field errors, cleaned values preserved, nothing saved.
- Email max stays at 120 to match `users.email` and `employer_profiles.contact_email`; stored lowercase. Digits are allowed in emails, but a digits-only local part is not.
- Full name accepts Unicode letters/spaces/hyphen/apostrophe/period, ≥2 letters, no digits. Organization name requires letters to outnumber digits, so `3M Egypt` and `Brightworks 2` pass while `23456` and `A12345` fail.
- Password rule applies only when a new password is set (registration; any future change-password path), never at login. Strength errors list missing requirements exactly and never include the password itself.
- Website accepts bare domains and prepends `https://`; it rejects credentials, IP/localhost, ports, bad labels, and non-http(s) schemes. Normalized host is lowercase with trailing slash/fragment removed.
- Meaningful text is a deterministic offline heuristic (letters ratio, word-length/noise limits, no-vowel and average-length checks for Latin text, unique/common-word checks, forgiving context matching). It is a quality filter, not semantic AI; unusual valid prose could be rejected and some nonsense could pass.
- Skills and eligibility remain human-readable comma-separated/text values in the existing columns. `0` skills is valid for a draft; publish requires 1–15. Forged values are rejected unless they exactly equal the unchanged legacy stored value.
- New CSS reuses existing colors/tokens/classes; no framework, font, palette, CDN, or library was added. Interactive controls are keyboard accessible with labels/aria and ~44px hit areas.

### Exact untested items (do not claim otherwise)
- MySQL was not available/started locally. `schema.sql`, `seed.sql`, `seed_employer.sql`, and migration `003` were **not executed against a live MySQL 8 database**; only reviewed and exercised through in-memory pytest stand-ins.
- Browser/manual UI checks were **not run**: password eye toggle and strength highlight, industry "Other" reveal, dropdowns/legacy selected values, skills picker chips/custom skill/de-dup, 360px layout, keyboard focus and screen-reader labels.
- NFR-03 session/security checks were **not run**.
- No browser automation, no live DB integrity/CHECK enforcement, and no deployment configuration was validated.

### Manual checklist (to run before PR)
1. Start MySQL 8. On a fresh DB run `schema.sql` first; on an existing DB run migration `003` **before** `seed_employer.sql` (otherwise the seed fails with `Unknown column 'city' in 'field list'`). Then run `seed.sql`, `seed_employer.sql`, and rerun migration `003` to confirm it is safe twice.
2. Register a student and an employer with `StrongPass123!`: confirm both get the same name/email/password errors, email is stored lowercase, password is not re-rendered, and the eye toggle shows/hides with correct `aria-label`/`aria-pressed`.
3. Confirm a seeded account with `Password123` logs in; confirm a weak password is rejected only on registration, not login.
4. Open `/employer/profile`: choose each industry, verify "Other (specify)" reveals the custom input and saves title-cased text; verify City/Country/Type dropdowns, legacy values stay selected, and `location` still reads `Cairo, Egypt`.
5. Try `23456`, `A12345`, `3M Egypt`, `Brightworks 2`, `https://user:pass@example.com`, `ftp://example.com`, and `brightworks.example.com`; confirm the exact messages and normalization.
6. Open the listing editor: select grouped skills, add a custom skill, duplicate a skill, publish with 0 skills / short description / forged eligibility; confirm 1–15 de-duped skills and human-readable eligibility storage.
7. Check an unchanged legacy eligibility/dropdown value on edit; check forged `status`, `employer_id`, `employer_profile_id`, `verification_status` are ignored.
8. Resize to 360px, tab through every new control, verify labels/errors and ~44px tap targets; confirm no new framework/font/palette/CDN was introduced.

### Status
- Part 2 (FR-12 close, FR-13 archive, FR-27 report, FR-28 moderation, consolidated schema/seed, `.env.example`, NFR-03, report sections/PR description) remains pending on `feature/moderation-and-schema`. `origin/feature/admin-accounts` has Rozina's `ModerationAction`; no competing model/table was created.
- All commits for Round 2 are local only on `fix/employer-input-validation`. Nothing was pushed, no PR was opened or merged, and no write to GitHub was performed.

## Phase 5 — Handoff Assessment & Checklist

### Checklist
- [x] Verify `feature/moderation-and-schema` merge of `main` + `origin/feature/admin-accounts`, no conflict markers, all 280 baseline tests pass
- [x] Read Rozina's `ModerationAction`, `notify()`, admin/notification controllers & templates, and read-only inspect `origin/feature/docker-ci`
- [ ] `reports` table in `schema.sql`, FK on `moderation_actions.report_id`, `hidden` status, migration `004_reports_and_report_fk.sql`
- [ ] Optional shared-connection / `commit=False` support on `ModerationAction.record()` and `notify()`/`Notification.create()` + atomic `moderation_service.py`
- [ ] `Report` model + `tests/conftest.py` stand-in
- [ ] FR-27 Report Opportunity (validator, controller, form, detail page button, tests)
- [ ] FR-28 Review Reports and Moderate Listings (admin queue, detail, hide/dismiss, search exclusion check, employer hidden state, tests)
- [ ] FR-12 Close Opportunity & FR-13 Archive Opportunity review, gaps fixed (archived filter/tab, hidden guard, deadline helper), tests
- [ ] Consolidated `schema.sql` + single `seed.sql` (remove superseded seed files, add smoke test)
- [ ] `.env.example` aligned with `config.py` and `origin/feature/docker-ci`
- [ ] NFR-03 responsive layout fixes, automated check (`tests/nfr03_layout_check.py`), screenshots, and manual `usability-test-sheet.md`
- [ ] End-to-end verification, `docs/report/fedaa-sections.md` (+ `.docx`), `docs/PR_DESCRIPTION_fedaa.md`

### Handoff inspection findings
- **Branch & merge status:** Already on `feature/moderation-and-schema` at `743c972` ("Merge admin-accounts work and align test passwords with registration rules"), which contains both `main` (`05afe93`) and `origin/feature/admin-accounts` (`c980e8d`). Zero conflict markers exist in the repo.
- **Uncommitted edits found:** `src/app/utils/constants.py` had `REPORT_DESC_MIN = 10`, `REPORT_DESC_MAX = 1000`, `REPORT_DESC_MIN_WORDS = 2`, `ADMIN_NOTE_MAX = 500` added; `src/app/utils/validators.py` imported `ADMIN_NOTE_MAX`. Kept for the FR-27/28 implementation.
- **Baseline test run:** `python -m pytest -q` passed **280 tests** (0 failed, 0 skipped).
- **Phase 4 work verified intact:** `validators.py`, `constants.py`, `auth/_password_field.html`, `password_toggle.js`, `skills_picker.js`, and `003_employer_profile_city_country_type.sql` are all present and working.
- **Rozina's `docker-ci` branch inspection (read-only):** `docker-compose.yml` mounts `./src/database/schema.sql`, `seed.sql`, `seed_employer.sql`, `seed_cv_applications.sql` into `/docker-entrypoint-initdb.d/`, uses `DB_PASSWORD` (also for `MYSQL_ROOT_PASSWORD`), `DB_NAME=icp_db`, `DB_USER=root`, `DB_PORT=3306`, `DB_HOST=db`, `SECRET_KEY`, `UPLOAD_FOLDER=/app/uploads`. `.env.example` on `docker-ci` lists `SECRET_KEY`, `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME`. Note: `src/app/config.py` reads `SECRET_KEY`, `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME`, and `UPLOAD_FOLDER`.
- **Environment availability:** Local MySQL port 3306 is closed and Docker Desktop daemon is not running, so live MySQL execution is deferred to manual/CI verification (a graceful-skip smoke test will be included). Python `playwright` and `python-docx` are installed locally.


