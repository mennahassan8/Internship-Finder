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

