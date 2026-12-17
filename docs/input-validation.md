# Input Validation (Fedaa ? Phase 4 scope)

This document covers input restrictions for **my Phase 4 module only**:
- FR-07 Manage Organization Profile
- FR-09 Create Opportunity Draft
- FR-10 Edit Opportunity
- FR-11 Publish Opportunity

Out of scope (not modified): registration/login/student profile, CV upload/apply, search filters. Any missing validation noticed there is listed in `docs/phase5-fedaa-notes.md` under "Out of scope findings".

## Enforcement layers (defense in depth)

1. **Server-side (authoritative):** `src/app/utils/validators.py` centralizes normalization and validation. It returns cleaned values + field-level errors. Controllers whitelist only known form fields and never trust raw request data (extra fields such as `status`, `employer_id`, `verification_status` are ignored). Invalid submissions return HTTP 400, show field-level errors, keep entered values, and save nothing.
2. **Client-side (usability):** HTML5 constraints in `src/app/views/employer/profile.html` and `src/app/views/employer/listing_editor.html` (`required`, `maxlength`/`minlength`, `type=email/tel/url/date`, `pattern` + title hints, `<select>` for enums).
3. **Database/model consistency:** model limits/constants aligned with validation; schema keeps existing column names/types compatible (no column renames). See notes for DB changes.

## Common rules

- Trim leading/trailing whitespace, collapse repeated inner spaces, normalize Unicode (NFC).
- Reject control characters / NUL bytes.
- Single-line fields reject `<` and `>` (prevents script/tag injection in text fields).
- Long text fields are plain text only (no `<`/`>`), must contain meaningful letters, and reject repeated-character noise.
- Errors are field-level and human-readable; values are preserved on error; nothing is saved on invalid submit.
- Parameterized SQL / existing DB access patterns only (no string-built SQL).
- Ownership enforced server-side (employer can edit only own organization/listings). URL IDs are integers via Flask route converters; ownership is rechecked.
- Existing business rules preserved: suspended/unapproved employer cannot publish (FR-11), and status/owner cannot be changed through form fields.

## FR-07 Organization Profile (`/employer/profile`)

| Field | Required | Rules |
|---|---|---|
| Organization name | Yes | 2-100 chars; must contain at least one letter; allowed letters (Unicode), digits, spaces, `& . , ' - ( )`; no `<`/`>`. |
| Description | Yes | 20-1000 chars plain text; must contain letters/meaningful text; no `<`/`>` or control chars. |
| Industry | Yes | 2-60 chars; must contain a letter; allowed letters, spaces, `& - /`. (Kept as text input to match existing UI/DB; constrained.) |
| Location | Yes | 2-100 chars; must contain a letter; allowed letters, digits, spaces, `, . - '`. |
| Contact email | Yes | Valid `local@domain.tld` format; local part must include a letter and cannot be digits-only; allowed local chars letters/digits/`._+-`; domain labels letters/digits/hyphens; TLD >=2 letters; no spaces, no consecutive dots; max 120 chars (DB-safe); stored lowercase. |
| Contact phone | No | Optional. 7-15 digits after stripping formatting; allowed `+`, spaces, digits, `-`, `( )`; no letters. |
| Website | No | Optional. Valid `http://` or `https://` URL with a real host containing a dot; max 255 chars; no spaces; rejects `javascript:`/`data:`/other schemes. |
| Organization size | No | Optional. Must be one of the allowed fixed options (`1-10`, `11-50`, `51-200`, `201-500`, `501-1000`, `1000+`). |
| Contact person name | N/A | Not present in current form/model; no DB/UI field added. If added later, rule: 2-60 chars, Unicode letters/spaces/`- ' .` only, no digits. |

## FR-09 / FR-10 / FR-11 Opportunity (`/employer/listings/...`)

| Field | Draft (FR-09) | Publish (FR-11) | Rules |
|---|---|---|---|
| Title | Required | Required | 3-100 chars; must contain at least one letter; allowed letters, digits, spaces, `& . , + # / ( ) -`; no `<`/`>`. |
| Description | Optional | Required | 30-5000 chars plain text when provided/required; must contain meaningful letters; no `<`/`>` or control chars. |
| Type | Optional | Required | Fixed set only (existing repo values): `internship`, `full_time`, `part_time`, `training`, `other`. |
| Location | Optional | Required unless remote | 2-100 chars; must contain a letter; allowed letters, digits, spaces, `, . - '`. |
| Work arrangement / remote status | Optional | Required | Fixed set only: `on_site`, `remote`, `hybrid`. |
| Required skills | Optional | Required (>=1) | Comma-separated list; 1-15 skills; each 1-40 chars; allowed letters/digits/spaces/`+ # . / -` (supports C++, C#, .NET, CI/CD); trims and de-duplicates case-insensitively; rejects empty items (`,,`). |
| Eligibility | Optional | Required | 5-500 chars plain text; must contain meaningful letters; no `<`/`>`. |
| Deadline | Optional | Required | Valid ISO date (`YYYY-MM-DD`), real calendar date; must not be in the past on create/edit (FR-10); must be in the future to publish (FR-11); max 2 years ahead. |
| Application instructions | Optional | Optional | Plain text, max 1000 chars when provided; no `<`/`>`. |

## Security / integrity notes

- Form handlers whitelist only known fields. Forged fields (`status`, `employer_id`, `verification_status`, etc.) are ignored.
- Ownership checks prevent editing/publishing/closing/archiving another employer's listing.
- Publish still requires approved employer profile and draft status (existing FR-11 behavior preserved).
- Edit remains limited to draft/published listings; published edits keep status/publication date.
- All user-visible text is rendered escaped by Jinja templates (no raw HTML rendering added).

## Files (Part 1)

- `src/app/utils/validators.py` ? central normalization/validation
- `src/app/models/employer_profile.py` ? uses central validator + cleaned values
- `src/app/models/opportunity.py` ? uses central validator + cleaned values
- `src/app/controllers/employer_profile_controller.py` ? whitelist + field errors + keep values
- `src/app/controllers/opportunity_controller.py` ? whitelist + field errors + keep values
- `src/app/views/employer/profile.html` ? HTML5 constraints / field errors
- `src/app/views/employer/listing_editor.html` ? HTML5 constraints / field errors
- `tests/test_input_validation.py` ? validator unit tests
- `tests/test_employer_opportunities.py` ? updated assertions for tightened rules
