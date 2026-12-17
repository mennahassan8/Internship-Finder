# Technical Report Sections — Fedaa (CSAI 203, Team 05, Phase 5)

> Scope: FR-12, FR-13, FR-27, FR-28, consolidated database/seed/configuration, NFR-03 responsive
> design and usability evidence, and the Phase 4 input-validation work.
> Every statement below describes functionality that exists in the repository and was exercised by
> the automated test suite, the live MySQL end-to-end verification script, or both. Manual usability
> testing with real testers has **not** been performed yet; the test sheet is ready and its results
> must stay blank until those sessions happen.

---

## 1. Listing Lifecycle Management — FR-12 (Close Opportunity) and FR-13 (Archive Opportunity)

### 1.1 Purpose

FR-12 lets an employer retire a live listing without deleting it. Closing stops new applications
while keeping the listing publicly readable and preserving every application already received.
FR-13 lets an employer move a listing out of active management into a private archive once it is no
longer needed, without losing the record or its applications. Together the two requirements define a
controlled lifecycle: `draft → published → closed → archived`, with `hidden` reserved for
administrative action (FR-28).

### 1.2 Implementation

- **Model (`src/app/models/opportunity.py`).** `STATUSES = ("draft", "published", "closed", "archived", "hidden")`,
  labels and badge classes for every status. `is_open()` is the single eligibility predicate:
  a listing is open only when `status == "published"` and its deadline is today or later. `set_status()`
  validates the target status and accepts an optional shared connection (`db=..., commit=...`) so it can
  participate in the moderation transaction. `list_by_employer()` excludes archived rows,
  `list_archived_by_employer()` returns only archived rows for the Archived tab.
- **Controller (`src/app/controllers/opportunity_controller.py`).**
  - `POST /employer/listings/<id>/close` (`close_listing`) accepts only `published` listings and sets `closed`.
  - `POST /employer/listings/<id>/archive` (`archive_listing`) refuses `published` with the message
    "Close this published listing first before archiving it." and accepts only `draft` or `closed`.
  - `_owned_listing()` loads the listing and aborts 404 when it does not belong to the signed-in
    employer's profile, so ownership is enforced server-side on every lifecycle action.
  - `listing_manager()` supports `?tab=active` (default) and `?tab=archived` and computes published/draft counters.
- **Views.**
  - `src/app/views/employer/listing_manager.html` shows the Active / Archived tabs, the status badge
    for each listing, and the allowed action per status: **Publish/Archive** for drafts, **Close** for
    published listings (with a JavaScript `confirm()` confirmation step explaining that existing
    applications are kept), **Archive** for closed listings, and a read-only explanation for hidden
    listings. Closed listings have no Close button, so the client never offers an illegal transition.
  - `src/app/views/opportunities/detail.html` keeps closed listings publicly viewable, labels them
    "Closed", replaces the Apply control with a disabled "Applications closed" button and shows an alert.
  - `src/app/views/applications/browse.html` (student open-opportunities list) is fed by
    `Opportunity.list_published()`, which selects only `status = 'published'` listings whose deadline
    is not before `CURDATE()`.
- **Application eligibility (`src/app/models/application.py`).** `validate_submission()` refuses any
  listing that is not open: closed listings return "This opportunity is closed and no longer accepting
  applications." and expired deadlines return "The application deadline for this opportunity has passed."
  This is the same `is_open()` rule used by the detail page Apply button and the student browse list,
  so all three surfaces agree.

### 1.3 Important business rules

1. Only the owning employer can close or archive a listing (non-owners receive 404).
2. Only a `published` listing can be closed; `draft`, `closed`, `archived` and `hidden` listings are refused.
3. A closed listing remains publicly viewable at `/opportunities/<id>` but accepts no new applications.
4. Existing applications are never deleted or modified by close or archive.
5. An expired deadline makes a published listing behave as closed everywhere (Apply button, browse list, submission).
6. Archived listings disappear from public search, public details (404) and the student open list.
7. Only `draft` and `closed` listings can be archived; `published` must be closed first and `hidden`
   can never be archived by an employer.
8. Archived listings stay accessible to their owner through the Archived tab.
9. A close action requires an explicit confirmation step in the UI.

### 1.4 Design decisions

- **Status column instead of row deletion.** Closing/archiving changes `opportunities.status`; no row
  is removed, so applications (which reference `opportunity_id`) stay valid and auditable.
- **One eligibility predicate.** Reusing `Opportunity.is_open()` in the model, both controllers and
  templates eliminates rule drift between the Apply button, the browse list and POST submission.
- **Server-side authority.** The manager template hides or shows buttons for usability, but every
  route re-checks ownership and current status; forged POSTs are rejected with the same messages.
- **No rewriting of Phase 4 code.** The existing editor/publish validation flow was kept; only the
  lifecycle transitions, tab filter and hidden-status guard were refined.

### 1.5 Integration with other modules

- **Applications / CV module:** `Application.validate_submission()` consumes `is_open()`;
  `applications` rows are untouched by lifecycle transitions.
- **Search/discovery module:** `Opportunity.search()`, `list_published()` and `find_public()` all
  filter out non-public states (`draft`, `archived`, `hidden`) and expired deadlines.
- **Notification module:** the employer's notification center displays the `listing_hidden` notice
  produced by FR-28; lifecycle actions themselves do not send notifications in this phase.
- **Moderation module (FR-28):** hidden listings are read-only for employers, and moderation only
  ever sets `hidden` through a transactional service.

### 1.6 Testing performed

- `tests/test_employer_opportunities.py` (57 tests, includes Phase 4 and lifecycle tests) covers:
  close keeps listing viewable and blocks new applications; expired deadline treated as closed;
  non-published listings cannot be closed (parametrised draft/closed/archived/hidden); ownership
  enforcement (404 for another employer); archive from closed/draft moves to the Archived tab and
  preserves applications; archive refused for published and hidden listings.
- Live MySQL script `docs/testing-evidence/phase5_live_verify.py` repeats the close/archive flow
  through real HTTP sessions and asserts database rows (55/55 checks passed; output in
  `docs/testing-evidence/phase5-live-results.txt`).

### 1.7 Screenshot placeholders

- Employer listing manager (desktop): `docs/testing-evidence/nfr03/screenshots/1280x800/06-employer-listing-manager.png`
- Employer listing manager (mobile 360px): `docs/testing-evidence/nfr03/screenshots/360x740/06-employer-listing-manager.png`
- Closed listing public detail (to capture during manual walkthrough): `[placeholder — closed listing detail page]`
- Archived tab (to capture during manual walkthrough): `[placeholder — /employer/listings?tab=archived]`

---

## 2. Reporting and Moderation — FR-27 (Report Opportunity) and FR-28 (Review Reports and Moderate Listings)

### 2.1 Purpose

FR-27 gives any signed-in user a structured way to flag a suspicious or inappropriate public
listing. FR-28 gives administrators a queue to review those reports and either hide the listing
(removing it from public view and notifying the employer) or dismiss the report (leaving the listing
visible). Moderation actions are audited and executed atomically.

### 2.2 Implementation

**Data layer**

- `reports` table (schema + migration 004): `report_id`, `reporter_user_id`, `opportunity_id`,
  `reason ENUM('suspicious_scam','misleading_information','inappropriate_content','discriminatory','other')`,
  `description TEXT NULL`, `status ENUM('open','dismissed','actioned') DEFAULT 'open'`,
  `created_at`, `resolved_at`, with foreign keys to `users` and `opportunities` and indexes on
  status and opportunity.
- `moderation_actions.report_id` gains `CONSTRAINT fk_moderation_report FOREIGN KEY (report_id) REFERENCES reports(report_id)`.
- `Opportunity.status` includes `hidden`; `notifications.notification_type` supports `listing_hidden`.
- `src/app/models/report.py`: `Report.create()`, `find_by_id()`, `has_open_report()`, `list_open()`,
  `find_detail()`, `resolve()`, `resolve_open_for_opportunity()`. `resolve*()` use a conditional
  `WHERE status = 'open'` update and return the affected row count, so a concurrent second decision
  cannot overwrite a resolved report.

**FR-27 — submitting a report**

- `src/app/controllers/report_controller.py`, blueprint routes
  `GET/POST /opportunities/<id>/report`, protected by `@login_required` (guests are redirected to
  `/login?next=...`).
- `Opportunity.find_public()` limits reporting to publicly visible listings (published or closed);
  draft, archived, hidden and missing listings return 404.
- The owner check compares the signed-in `user_id` with the organization's owner `user_id` and
  refuses self-reports.
- `Report.has_open_report()` prevents duplicate open reports by the same user on the same listing.
- `src/app/utils/validators.py::validate_report()` validates the reason against the fixed
  allow-list (labels: Suspicious or scam, Misleading information, Inappropriate content,
  Discriminatory, Other) and validates the optional description with the shared meaningful-text
  validator (10–1000 characters, at least 2 words, plain text) when provided. Forged reasons are
  rejected server-side with HTTP 400 and nothing is inserted.
- On success the report is stored with status `open` and the user sees the confirmation flash
  "Thank you. Your report has been submitted for administrator review."
- `src/app/views/opportunities/detail.html` shows a "Report listing" button to signed-in non-owners;
  `src/app/views/opportunities/report.html` renders the accessible form with inline field errors.

**FR-28 — moderation queue and actions**

- `src/app/controllers/moderation_controller.py`, blueprint `/admin/reports`, every route guarded by
  `@role_required("admin")` (students/employers get 403, guests are redirected to login).
- `GET /admin/reports` lists open reports newest first (`ORDER BY r.created_at DESC, r.report_id DESC`)
  with listing title, employer, reason badge, reporter name, date and a Review link; below it,
  recent `hide_listing` / `dismiss_report` audit entries. Resolved reports leave the open queue.
- `GET /admin/reports/<id>` shows report details (reason, reporter, status, description) and the
  reported listing (with the listing's own status badge, a public listing link when applicable) plus
  the moderation decision form with an optional note (max 500 characters, plain text).
- `src/app/services/moderation_service.py` implements the two atomic operations:
  - `hide_reported_listing(report_id, admin_id, action_note)` — re-checks that the report exists and
    is open; on the request's single connection (`autocommit=False`) it (1) resolves the report as
    `actioned` with `resolved_at = NOW()` (conditional update, raising if 0 rows changed),
    (2) resolves any **other open reports for the same listing** as `actioned`,
    (3) sets the listing status to `hidden`, (4) records
    `ModerationAction.record(admin_id, "hide_listing", opportunity_id=..., report_id=..., action_note=...)`,
    (5) calls `notify(employer_user_id, "listing_hidden", message)`. All five steps share the
    connection with `commit=False`; a single `db.commit()` at the end commits them together and any
    exception triggers `db.rollback()` before re-raising.
  - `dismiss_report(report_id, admin_id, action_note)` — resolves the report as `dismissed` with
    `resolved_at`, leaves the listing unchanged, and records
    `ModerationAction.record(admin_id, "dismiss_report", opportunity_id=..., report_id=..., action_note=...)`
    in the same all-or-nothing transaction.
- **Integration with Rozina's work (no duplicate systems).** The existing
  `ModerationAction.record()` (FR-08/FR-29) and `notify()` / `Notification.create()` (FR-25/FR-26)
  were reused as-is apart from small optional keyword arguments (`db=None, commit=True`) that allow
  them to join a caller-managed transaction. No second notification system, audit model or table was
  introduced.
- Hidden listings vanish from `Opportunity.search()`, `list_published()` and `find_public()`; the
  employer listing manager lists them with a Hidden badge and the explanation that the listing was
  hidden by an administrator and cannot be edited, closed or archived; the edit/publish/close/archive
  routes refuse them with the existing status messages. The employer notification center shows the
  "Listing hidden" notification with the listing title.

### 2.3 Important business rules

1. Any authenticated user except the listing owner can report a Published or Closed listing; guests
   are redirected to login.
2. Only open reports from the same user on the same listing are rejected as duplicates.
3. The reason must be one of the five allow-listed values; the description is optional but must be
   meaningful plain text (10–1000 characters, at least 2 words) when entered.
4. New reports are always stored with status `open`.
5. Only administrators can view the queue/detail or perform hide/dismiss; all other roles receive 403.
6. Reported listings stay visible while a report is open; only hiding removes them.
7. Hiding resolves the acted report and all other open reports on that listing as `actioned`,
   stamps `resolved_at`, writes one `hide_listing` audit row, and sends one `listing_hidden`
   notification to the employer's **user** account (not the employer profile id).
8. Dismissing changes the report to `dismissed`, keeps the listing status unchanged, writes a
   `dismiss_report` audit row, and sends no employer notification.
9. A resolved report cannot be hidden or dismissed again.
10. Any failure inside hide/dismiss rolls back every write (listing, reports, audit row, notification).

### 2.4 Design decisions

- **Transactional boundary in a service.** Put the multi-table workflow in
  `services/moderation_service.py` rather than the controller so it can be tested in isolation and so
  the controller stays thin. Reused optional `db`/`commit` parameters instead of refactoring Rozina's
  models, keeping her existing call sites unchanged.
- **Conditional updates instead of read-check-write only.** `UPDATE ... WHERE status = 'open'`
  returning `rowcount` protects against double-submission and concurrent admins.
- **Resolve sibling reports.** Leaving other open reports on a now-hidden listing in the queue would
  create stale work items, so they are closed as `actioned` in the same transaction.
- **Duplicate-column bug found and fixed during live verification.** The first version of
  `Report.find_detail()` selected both `r.status` and `o.status` (and `created_at`) without aliases;
  PyMySQL's dict cursor keeps the first `status` key, so the opportunity object received the report's
  status (`open`) instead of its own (`published`), showing a wrong badge and hiding the
  "View public listing" link. The query now aliases every report and opportunity column
  (`report_status`, `opp_status`, …). A regression assertion was added to the live smoke test and to
  the end-to-end script.

### 2.5 Integration with other modules

- **Auth/session module:** uses `login_required`, `role_required`, CSRF token injection and the
  shared session user id.
- **Notification module (Rozina, FR-25/26):** `notify()` type `listing_hidden` added to
  `TYPE_LABELS`; notification center lists it with an unread badge.
- **Employer approval / account admin (Rozina, FR-08/29):** `ModerationAction.record()` and
  `list_recent()` reused for the audit trail; the queue's history section filters to
  `hide_listing`/`dismiss_report`.
- **Search/applications:** hidden listings are excluded by the same public filters used by FR-12/13;
  applications already submitted to a hidden listing remain intact.
- **Frontend:** `admin/moderation_queue.html`, `admin/report_detail.html`,
  `opportunities/report.html`; base navigation shows a "Reports" link for administrators.

### 2.6 Testing performed

- `tests/test_moderation.py` — 19 tests: guest redirect and no report button; valid report with
  confirmation; parametrised invalid/forged report data stores nothing; owner self-report refused;
  duplicate open report refused; non-public listing not reportable; non-admin blocked on every
  moderation route; queue ordering newest-first and resolved exclusion; hide updates status,
  resolves all open reports with timestamp, logs the exact action and notifies the employer user
  (not profile) id; dismiss keeps listing visible and logs; resolved report cannot be acted on twice;
  invalid admin note rejected; simulated mid-transaction failure rolls everything back; employer
  hidden listing read-only; real SQL filters exclude hidden/draft/archived/closed/expired.
- Live MySQL end-to-end `docs/testing-evidence/phase5_live_verify.py` — 55/55 checks: student report
  → second reporter on same listing → duplicate refused → forged reason 400 → admin queue/detail →
  hide → listing hidden, both reports actioned with `resolved_at`, audit row, employer notification,
  search/details exclusion, applications preserved, employer read-only manager + notification center
  → dismiss another report → employer close + archive with application preservation.

### 2.7 Screenshot placeholders

- Moderation queue desktop: `docs/testing-evidence/nfr03/screenshots/1280x800/08-moderation-queue.png`
- Moderation queue mobile: `docs/testing-evidence/nfr03/screenshots/360x740/08-moderation-queue.png`
- Moderation detail desktop/mobile: `.../1280x800/09-moderation-detail.png`, `.../360x740/09-moderation-detail.png`
- Report form desktop/mobile: `.../1280x800/07-report-form.png`, `.../360x740/07-report-form.png`
- Report form with validation error on mobile: `.../360x740/11-report-form-validation-errors.png`
- Employer hidden listing + notification center: `[placeholder — capture during manual walkthrough with a hidden listing on an active employer account]`

---

## 3. Database Schema, Consolidated Seed, Migration 004 and Environment Configuration

### 3.1 Purpose

Provide one authoritative, idempotent database definition (`src/database/schema.sql`), one
re-runnable demo data set (`src/database/seed.sql`), an idempotent upgrade path for existing
databases (migration `004_reports_and_report_fk.sql`) and a clean environment template
(`.env.example`) that matches the application and Docker/CI expectations.

### 3.2 Implementation

- **Consolidated schema (`src/database/schema.sql`).** Creates `icp_db` (utf8mb4 /
  utf8mb4_unicode_ci) and all tables with `CREATE TABLE IF NOT EXISTS` in FK-safe order:
  `users`, `student_profiles`, `employer_profiles` (including Phase 4 `city`, `country`,
  `organization_type`), `opportunities` (status ENUM includes `hidden`; index on `status, deadline`),
  `cvs`, `applications` (unique student/opportunity, indexes), `application_status_history`,
  `interviews`, `saved_opportunities`, `notifications`, `reports` (new), `moderation_actions`
  (including `fk_moderation_report`). All tables are InnoDB with utf8mb4 defaults inherited from the
  database; primary keys, foreign keys, check constraints and indexes are defined; column names used
  by existing models were not renamed.
- **Migration 004 (`src/database/migrations/004_reports_and_report_fk.sql`).** Creates `reports` if
  missing; conditionally adds `fk_moderation_report` only when `moderation_actions` exists and the
  constraint does not; conditionally widens `opportunities.status` to include `hidden` by inspecting
  `information_schema.COLUMNS`. Uses prepared dynamic SQL so it is safe to run repeatedly.
- **Consolidated seed (`src/database/seed.sql`).** Single idempotent file replacing the earlier
  `seed.sql`, `seed_employer.sql` and `seed_cv_applications.sql` (the latter two were removed).
  Uses `INSERT IGNORE` / `INSERT ... SELECT ... WHERE NOT EXISTS` / `ON DUPLICATE KEY UPDATE` keyed
  on natural identifiers so a second run creates no duplicates. Contains:
  - Required accounts: `admin@icp.edu`, `maya@university.edu`, `laila@university.edu` (suspended),
    `hr@brightworks.com` (approved employer), `jobs@niletech.com` (pending employer),
    `omar@university.edu`, plus `sara@example.com`, `suspended.hr@example.com`,
    `rejected.hr@example.com`. All password hashes are Werkzeug scrypt hashes of `Password123`
    (verified by the live script).
  - Employer profiles in approved / pending / rejected / suspended-user states.
  - Ten listings covering `published` (including one expired deadline), `closed`, `archived`,
    `hidden` and `draft` states.
  - CVs, applications across statuses with status history, an interview, saved opportunities,
    read/unread notifications, four reports (2 open, 1 dismissed, 1 actioned) and six moderation
    actions (approvals, suspensions, hide, dismiss).
- **Environment template (`.env.example`).** Documents every variable read by `src/app/config.py`:
  `SECRET_KEY`, `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME`, and the optional
  `UPLOAD_FOLDER` (commented, defaults to `./uploads`, Docker uses `/app/uploads`). Values are
  non-sensitive placeholders with explanatory comments matching Docker Compose (`DB_HOST=db` in
  Docker, `localhost` locally). `.env` is ignored by `.gitignore`; `.env.example` is tracked.

### 3.3 Important business rules / constraints

- Every table is InnoDB and inherits utf8mb4.
- Reports and moderation actions reference users and opportunities by FK; `moderation_actions.report_id`
  references `reports.report_id`; deleting a user who authored reports is restricted rather than
  silently cascading.
- `applications` has a unique `(student_profile_id, opportunity_id)` key backed by an InnoDB unique index.
- Demo credentials are `Password123` for every seeded account; the admin account is
  `admin@icp.edu / Password123`.
- Seed execution twice must produce the same row counts (9 users, 4 students, 4 employers,
  10 opportunities, 2 CVs, 5 applications, 13 history rows, 1 interview, 2 saved opportunities,
  5 notifications, 4 reports, 6 moderation actions).

### 3.4 Design decisions

- **Idempotency everywhere.** `IF NOT EXISTS`, `INSERT IGNORE`, natural-key lookups and
  information_schema-guarded dynamic SQL let CI, Docker init and local developers re-run files
  without state checks.
- **No column renames.** Existing Phase 2–4 queries and models keep working; new data was added
  through additive columns/tables/migrations (`003`, `004`).
- **Seed consolidated instead of three overlapping files.** Previous seeds duplicated accounts and
  listings and depended on running order; one file with sub-selects by email/title is easier to
  reason about and is validated by the smoke test that asserts the old files no longer exist.

### 3.5 Integration with other modules

- Used by every model (`db.py` PyMySQL DictCursor, `autocommit=False`), by Docker init scripts
  (`schema.sql` + `seed.sql`) and by the smoke/live verification scripts.
- Migration `003` adds the Phase 4 employer columns; migration `004` adds FR-27/28 objects on top of
  an existing Phase 4 database.

### 3.6 Testing performed

- `tests/test_schema_seed_smoke.py` (2 tests): static assertions on schema/seed contents; and a live
  MySQL test (enabled with `RUN_MYSQL_SMOKE=1`) that creates a throwaway database, runs schema →
  seed → seed again → migration 004 → migration 004 again, verifies exactly one `fk_moderation_report`,
  checks the required admin account exists and (Phase 5 regression) verifies `Report.find_detail()`
  returns the report status and the opportunity status separately. **Result: 2 passed** against local
  MySQL 8.0.46.
- `docs/testing-evidence/phase5_live_verify.py` first block re-verifies the same idempotency on a
  throwaway database and asserts the `Password123` hash.

### 3.7 Required update outside this work

- `README.md` (maintained by Menna) still instructs running the removed files
  `seed_employer.sql` and `seed_cv_applications.sql`. Suggested replacement: run only
  `schema.sql` and `seed.sql`, and mention migration `004`. `deployment/SETUP.md` and
  `src/database/migrations/README.md` are already consistent.

---

## 4. NFR-03 — Responsive Design and Usability Testing

### 4.1 Purpose

Ensure every key screen remains usable without horizontal overflow at 360 × 740 px (small phone)
and 1280 × 800 px (laptop), with approximately 44 px tap targets, readable forms and validation
messages, a working mobile navigation menu and a usable skills picker.

### 4.2 Implementation

- **Viewport metadata:** `src/app/views/base.html` declares
  `<meta name="viewport" content="width=device-width, initial-scale=1">`.
- **Existing responsive rules reused:** the base stylesheet already collapses the top navigation
  behind a hamburger button (`#menu-btn`, `aria-expanded` toggled by inline JS) under 720 px,
  stacks stat cards, converts `.responsive-table` tables into labelled stacked cards under 720 px,
  and stacks two-column form rows under 620 px.
- **Explore/search page (`src/app/views/opportunities/index.html`, `src/app/static/css/style.css`):**
  the unstyled search form and result list were rebuilt with the existing card/button/field
  components. The keyword row wraps, filter fields use
  `grid-template-columns: repeat(auto-fit, minmax(min(100%, 170px), 1fr))`, result cards wrap and
  every text block uses `overflow-wrap: anywhere`, and below 480 px the search/apply buttons and
  result action become full width. No palette, font, framework or external library was introduced.
- **Tap targets:** `.btn` already had `min-height: 44px`, `.tab-link` 44 px, password toggle and
  skill chip remove buttons 44 px. The header Sign out button `.nav-logout` was increased from
  37 px to a 44 px minimum height so the desktop navigation also meets the target.
- **Skills picker:** the existing grouped checkbox picker, search filter, custom-skill entry and chip
  list use wrapping flex layouts and 40–44 px controls on small screens.
- **Automated check (`tests/nfr03_layout_check.py`).** A self-contained Playwright script that:
  1. creates a throwaway MySQL database from `schema.sql` + `seed.sql` (the user's `icp_db` is not
     touched);
  2. starts the real Flask app with the project virtualenv on a free port;
  3. signs in as student (`maya@university.edu`), employer (`hr@brightworks.com`) and admin
     (`admin@icp.edu`) with real CSRF-protected sessions;
  4. visits the nine required pages at both viewports, asserts HTTP 200 and
     `document.documentElement.scrollWidth <= window.innerWidth`, and scans the DOM for elements
     extending past the viewport and interactive controls smaller than 40 px;
  5. saves full-page screenshots to `docs/testing-evidence/nfr03/screenshots/<viewport>/`;
  6. exercises three 360 px interactions: opening/closing the mobile menu, submitting the report
     form empty to render a server-side validation error, and using the skills picker (tap an
     existing skill and add a custom skill "Django REST");
  7. writes `docs/testing-evidence/nfr03/layout-results.json` and `layout-results.md`.

### 4.3 Important results (actual run, 2026-12-17)

- **18 / 18 page checks passed** (9 pages × 2 viewports), each `scrollWidth == innerWidth` and HTTP 200.
- **3 / 3 interaction checks passed** at 360 × 740: mobile menu opens/closes with no overflow;
  report form validation error renders with no overflow; skills picker selects a skill, adds
  "Django REST" (hidden field updates, 4 chips rendered) with no overflow.
- **0** interactive controls below 40 px at 360 px after the `.nav-logout` fix (0 at 1280 px too).
- Full table and screenshots: `docs/testing-evidence/nfr03/layout-results.md`,
  `docs/testing-evidence/nfr03/layout-results.json`, `docs/testing-evidence/nfr03/screenshots/`.

| Page | Route | 360 × 740 | 1280 × 800 |
|---|---|---|---|
| Search / explore opportunities | `/opportunities` | PASS | PASS |
| Opportunity details | `/opportunities/1` | PASS | PASS |
| Application submission | `/student/applications/apply/1` | PASS | PASS |
| Organization profile | `/employer/profile` | PASS | PASS |
| Listing editor | `/employer/listings/1/edit` | PASS | PASS |
| Employer listing manager | `/employer/listings` | PASS | PASS |
| Report form | `/opportunities/2/report` | PASS | PASS |
| Moderation queue | `/admin/reports` | PASS | PASS |
| Moderation detail | `/admin/reports/1` | PASS | PASS |

### 4.4 Manual usability test kit

`docs/testing-evidence/nfr03/usability-test-sheet.md` contains the complete kit: four-tester
roster, verbatim prompts for the three scenarios (search, application submission, listing
publishing), 360 px and 1280 px test conditions, recording of unaided completion, time taken and
problems encountered, and the pass criterion "at least 3 of 4 testers complete each task unaided".
**The sheet is intentionally blank.** Real tester sessions have not yet been conducted, so no
manual usability pass/fail result is claimed in this report.

### 4.5 Design decisions and limitations

- The automated check is objective for overflow, HTTP status and control size, but it cannot judge
  visual polish, colour contrast or screen-reader announcements. Those remain part of the manual
  sessions and future accessibility review.
- Fonts are loaded from Google Fonts in `base.html`; the layout check blocks those requests so the
  test is deterministic offline, and the system font fallback is used during the check.
- The uncommitted search-page redesign and CSS additions left by the previous session were kept and
  verified rather than rewritten; the layout check is what validates them.

### 4.6 Screenshot references (actual evidence)

- 360 × 740: `docs/testing-evidence/nfr03/screenshots/360x740/01-search-explore.png` …
  `09-moderation-detail.png`, plus `10-mobile-nav-open.png`,
  `11-report-form-validation-errors.png`, `12-skills-picker-interaction.png`.
- 1280 × 800: `docs/testing-evidence/nfr03/screenshots/1280x800/01-search-explore.png` …
  `09-moderation-detail.png`.

---

## 5. Phase 4 Input Validation (FR-07, FR-09, FR-10, FR-11)

### 5.1 Purpose

Ensure employer-supplied data (registration fields, organization profile, listing editor) is
validated authoritatively on the server, with HTML5/JS constraints acting only as usability mirrors,
so invalid or forged data is never stored.

### 5.2 Implementation

- **Single source of truth (`src/app/utils/constants.py`).** All limits, option lists, skill groups,
  meaningful-text thresholds and regex patterns live here; `validators.py` re-exports them and the
  app context processor exposes them to Jinja as `validation`, so templates and server cannot drift.
- **Validators (`src/app/utils/validators.py`).** Deterministic offline validators for text cleaning
  (trim/collapse/NFC/control-character stripping), full name, email (letter required in local part,
  lowercase storage, max 120), password strength with reusable checklist, organization name
  (letters must outnumber digits), website normalization (https default, rejects credentials/IPs/
  non-http schemes), phone, industry, city/country/organization type, listing fields, deadline
  (valid ISO, not past, ≤ 2 years ahead, future required to publish), meaningful-text quality
  heuristic, and skills (1–15 on publish, de-duplicated, allowed characters).
- **Registration and shared password field.** `User.clean_registration()` returns cleaned data,
  errors and the password separately; the password is never echoed. `auth/_password_field.html`
  provides a real button toggling visibility with `aria-label`, `aria-pressed`, `aria-controls`
  and a 44 px hit area (`static/js/password_toggle.js`).
- **Organization profile.** Structured Industry dropdown with "Other (specify)", City/Country/Type
  fields backed by nullable columns added in migration
  `003_employer_profile_city_country_type.sql`; `location` continues to store `"<City>, <Country>"`;
  legacy values remain selectable and accepted unchanged.
- **Listing editor.** Grouped skills picker with custom entry and hidden-field synchronisation
  (`static/js/skills_picker.js`), readable eligibility dropdown with legacy value preservation,
  meaningful description/instructions, deadline rules; ownership and approval checks unchanged.
- **Error handling.** Invalid POSTs return HTTP 400, re-render the form with field-level errors next
  to each field, preserve entered values and save nothing. Extra or forged fields such as `status`,
  `employer_id` or `verification_status` are ignored.

### 5.3 Important business rules

- Server validation is authoritative; client-side constraints are convenience only.
- Invalid input never partially saves; nothing is written until all fields pass.
- Publishing requires all publish fields, a valid work arrangement, location unless remote, 1–15
  de-duplicated skills, meaningful description and a future deadline; saving a draft requires only a
  title (but still cleans/validates entered values).
- Pending or rejected employers can create/edit drafts but cannot publish.
- Email stored lowercase; password is never rendered back; website normalized to lowercase host
  with `https://` when scheme omitted.

### 5.4 Design decisions

- Keep human-readable values in existing columns (skills, eligibility, legacy industry/country)
  instead of adding join tables or renaming columns; add nullable structured columns only where the
  UI needed them.
- The meaningful-text check is a deterministic heuristic (letters ratio, word-length/noise limits,
  common-word and context checks), chosen to work offline without an external API; it is a quality
  filter, not semantic understanding, and is documented as such in `docs/input-validation.md`.
- Constants are injected into templates through a context processor to avoid hard-coded limits in
  Jinja.

### 5.5 Integration with other modules

Registration touches Rozina's auth module only through the shared name/email/password rules and the
reusable password macro; login/session/hashing behaviour is unchanged and seeded hashes still
authenticate. The opportunity controller/model references the same validators and constants; the
refined lifecycle (FR-12/13) and reporting (`validate_report`) reuse the same cleaning and
meaningful-text helpers.

### 5.6 Testing performed

- `tests/test_input_validation.py` — 20 tests for validator functions.
- `tests/test_employer_opportunities.py` — 57 tests including profile/listing validation, forged
  field handling, legacy values, deadline rules, skills de-duplication, approval guards.
- `tests/test_auth.py` (29) and `tests/test_security.py` (14) continue to pass unchanged apart from
  test password alignment.
- Full suite result at the end of Phase 5: **310 passed, 1 skipped** (the skip is the opt-in live
  MySQL smoke test, which passes when run with `RUN_MYSQL_SMOKE=1`; 311 collected).
- Detailed rules and manual checklist: `docs/input-validation.md` and Section "Round 2" of
  `docs/phase5-fedaa-notes.md`.

### 5.7 Screenshot placeholders

- Organization profile desktop/mobile: `docs/testing-evidence/nfr03/screenshots/1280x800/04-organization-profile.png`,
  `.../360x740/04-organization-profile.png`
- Listing editor with skills picker: `.../1280x800/05-listing-editor.png`, `.../360x740/05-listing-editor.png`,
  `.../360x740/12-skills-picker-interaction.png`
- Register/login password toggle validation errors: `[placeholder — capture on registration page with weak password]`

---

## 6. Traceability Summary and Pending Manual Work

| Item | Automated evidence | Live MySQL evidence | Pending manual work |
|---|---|---|---|
| FR-12 Close | `tests/test_employer_opportunities.py` (close/expired/ownership cases) | phase5_live_verify: close, viewability, applications preserved | Visual walkthrough of confirmation dialog |
| FR-13 Archive | same file (archive/archived tab/ownership cases) | phase5_live_verify: archive, Archived tab, hidden/public exclusion | Capture Archived tab screenshot |
| FR-27 Report | `tests/test_moderation.py` (report cases) | phase5_live_verify: report, duplicate, forged reason, guest redirect | None required |
| FR-28 Moderation | `tests/test_moderation.py` (queue/hide/dismiss/rollback/hidden cases) | phase5_live_verify: full hide/dismiss workflow, notification, atomic outcome | Screenshot of employer hidden listing with a hidden row |
| Schema / seed / migration 004 / .env.example | `tests/test_schema_seed_smoke.py` (static) | smoke test live (RUN_MYSQL_SMOKE=1) + phase5_live_verify idempotency assertions | Apply migration 004 to an existing local `icp_db` if needed |
| NFR-03 responsive | `tests/nfr03_layout_check.py`: 18/18 pages, 3/3 interactions | real Flask + real seeded data + Chromium screenshots | Four-tester usability sessions using `usability-test-sheet.md` |
| Phase 4 validation | `tests/test_input_validation.py`, `tests/test_employer_opportunities.py`, `tests/test_auth.py`, `tests/test_security.py` | exercised through app flows | Manual checklist in notes if desired |

**Known limitations stated honestly:** automated browser checks use headless Chromium only (no
Firefox/Safari run); manual usability results are pending real tester sessions; tests that rely on
in-memory stand-ins do not replace the live verification, which is why the live scripts are included;
README still references removed seed files until Menna updates it.
