# Input validation (Fedaa — Phase 4 + Round 2)

This document covers the validation I own:

- **Phase 4 / Round 1:** FR-07 Manage Organization Profile, FR-09 Create Opportunity Draft, FR-10 Edit Opportunity, FR-11 Publish Opportunity.
- **Round 2:** registration name/email/password rules and password visibility, organization profile structure (industry, city/country, type, website, description), and the listing editor skills picker / eligibility / meaningful description.

Registration code belongs to Rozina. Round 2 only touches the name, email and password rules, the shared password field, and their tests. Login/session logic, hashing, student university-email placeholders, CV/search, and other modules were not refactored.

## Enforcement layers (defense in depth)

1. **Server-side (authoritative):** `src/app/utils/validators.py` normalizes and validates every field and returns cleaned values plus field-level errors. Controllers whitelist known form fields; forged keys such as `status`, `employer_id`, `verification_status`, `employer_profile_id` are ignored. Invalid submissions return HTTP 400, preserve cleaned entered values, and save nothing.
2. **Client-side (usability):** HTML5 constraints in the existing Jinja templates (`required`, `maxlength`/`minlength`, `type=email/tel/url/date`, `pattern`, `<select>`). Numeric limits and HTML patterns are injected from `src/app/utils/constants.py` through the app context processor, so server and UI cannot drift.
3. **Database/model consistency:** model limits use the same constants. Existing column names and human-readable text are unchanged; new Round 2 columns are nullable and backfilled (see `src/database/migrations/003_employer_profile_city_country_type.sql`). On an existing DB, run migration `003` **before** `seed.sql`; otherwise the seed fails with `Unknown column 'city' in 'field list'`.

Common rules: trim/collapse whitespace, NFC normalize, reject control characters, plain text only (no `<`/`>`), parameterized SQL only, and server-side ownership checks. Values are preserved on error; nothing is saved on invalid submit.

## Registration (Round 2, shared by students and employers)

| Field | Rule |
|---|---|
| Full name | 2–60 chars; Unicode letters, spaces, hyphen, apostrophe, period only; at least 2 letters; digits rejected with `Full name can contain letters only (no numbers).` |
| Email | Valid `local@domain.tld`, max 120 chars (matches `users.email`); local part may use letters/digits/`._+-` but must contain a letter — digits-only local part is rejected with `Email must include letters before the @ (numbers alone are not allowed).`; no spaces, no consecutive dots; valid domain labels and alphabetic TLD ≥2; stored lowercase. |
| Password | 8–64 chars, no spaces, upper + lower + digit + special (`!@#$%^&*()_+-=[]{};':",.<>/?\|`~`); must not contain the email local part or full-name tokens of ≥4 chars; not in a small common-password list. Missing requirements are listed exactly, e.g. `Password needs a special character.` Login does **not** run the new-password rules, so existing demo hashes (`Password123`) still authenticate. |
| Role | Only `student` or `employer`. |
| Organization name | Required only for employer registration; same rules as profile organization name. |

The password is returned separately by `User.clean_registration()` and is never echoed into a re-rendered form or logged with form values. The reusable `auth/_password_field.html` macro renders a real `<button type="button">` with inline SVG eye/eye-off icons, `aria-label` toggling `Show password`/`Hide password`, `aria-pressed`, and a 44px hit area. `static/js/password_toggle.js` is vanilla JS and resets the field to hidden on load. The register-page strength checklist is guidance only; server validation remains authoritative. Login uses the same field macro but no strength checklist.

Student university-email domain behavior was not found in the code (only `.edu` placeholder labels/demo data); no rule was added, removed, or loosened.

## FR-07 Organization Profile (`/employer/profile`)

| Field | Required | Round 2 rule |
|---|---|---|
| Organization name | Yes | 2–100 chars; Unicode letters, digits, spaces, `& . , ' - ( )`; at least 2 letters and **more letters than digits** (`3M Egypt`, `Brightworks 2` pass; `23456`, `A12345` fail). Exact error: `Organization name must contain more letters than numbers.` |
| Industry | Yes | Fixed alphabetical `<select>` from `INDUSTRY_OPTIONS`, ending `Other (specify)`. Choosing Other reveals a text input: 2–60 chars, letters/spaces/`& , -`, ≥2 letters, no digits; saved title-cased. Legacy free text is kept selected and accepted when unchanged. |
| City | Yes | 2–60 chars, letters/spaces/hyphen/apostrophe/period, no digits. |
| Country | Yes | Fixed `COUNTRIES` `<select>` (Egypt first). Legacy value kept selected and accepted when unchanged. |
| Organization type | Yes | Fixed `<select>`: `Startup`, `National`, `International`; stored in the new `organization_type` column and shown as a badge. |
| Location | Derived | Still stored as the human-readable `"<City>, <Country>"` in the existing `location` column so search/details pages keep working. |
| Description / About | Yes | 50–1500 chars plain text, ≥10 words, deterministic meaningful-text heuristic, tolerant relevance check to name and industry. Off-topic filler gets `Describe what <Organization> does in <Industry> (for example your services, products, clients or mission).` Generic short error: `Description must be at least 50 characters.` |
| Contact email | Yes | Same shared email validator as registration; max 120 chars; stored lowercase. |
| Contact phone | No | 7–15 digits after stripping formatting; allowed `+`, spaces, digits, `-`, `( )`; no letters. |
| Website | No | Optional. Bare domains such as `brightworks.example.com` are auto-prefixed with `https://`; only http/https; no spaces/controls/credentials/IP/localhost/ports/bad labels/labels >63/length >255/non-letter TLD <2/consecutive dots. Generic error: `Enter a valid website such as https://www.example.com`; credentials error: `Website can't include a username or password.` Host is lowercased and trailing slash/fragment removed. |
| Organization size | No | Fixed options: `1-10`, `11-50`, `51-200`, `201-500`, `501-1000`, `1000+`. |
| Contact person name | N/A | No column/form field exists; none was added. |

## FR-09 / FR-10 / FR-11 Opportunity (`/employer/listings/...`)

| Field | Draft | Publish | Round 2 rule |
|---|---|---|---|
| Title | Required | Required | 3–100 chars, at least one letter, allowed letters/digits/spaces/`& . , + # / ( ) -`. |
| Description | Optional | Required | 50–5000 chars plain text, ≥10 words, same meaningful-text heuristic with context from title, type and skills. Short error: `Description must be at least 50 characters`. |
| Type | Optional | Required | Fixed existing values: `internship`, `full_time`, `part_time`, `training`, `other`. |
| Location | Optional | Required unless remote | 2–120 chars, at least one letter; human-readable text unchanged. |
| Remote status | Optional | Required | Fixed values: `on_site`, `remote`, `hybrid`. |
| Required skills | Optional | 1–15 | Skills picker with grouped checkboxes (repeated `required_skills` fields) plus a hidden comma-joined value; custom skill 2–40 chars, letters/digits/spaces/`+ # . / -`, ≥1 letter, no `</>`, no duplicates. De-duped case-insensitively and saved as the same comma-separated text (`Python, SQL, C++, C#, .NET, CI/CD`). `0` skills allowed for drafts. |
| Eligibility | Optional | Required | Fixed readable dropdown (`ELIGIBILITY_OPTIONS`) stored as human-readable text. Forged/new free text is rejected; an unchanged legacy stored value remains selected and accepted. |
| Deadline | Optional | Required | Real ISO date, future for publish, ≤2 years ahead. |
| Application instructions | Optional | Optional | If provided: 20–1000 chars, ≥4 words, meaningful-text junk checks; no topic relevance requirement. |
| Status / owner | Ignored | Ignored | Never taken from the form; publish still requires a draft, an approved employer, and ownership. |

## Meaningful-text heuristic (documented limitation)

`validate_meaningful_text()` is one deterministic offline heuristic, not semantic AI: normalize + length/word counts; letters ≥70% of non-space characters; no word >25 chars; no repeated-character run >3; no-vowel words ≤15% and average word length 2–14 for Latin text (skipped for Arabic); unique-word ratio ≥0.4; common stop-words or clear sentence structure; forgiving case-insensitive/stem relevance to provided context. It can miss unusual but valid prose and may reject deliberate nonsense that happens to satisfy the thresholds.

## Files

- `src/app/utils/constants.py` — limits, options, skills groups, word lists, HTML mirror patterns (single source of truth).
- `src/app/utils/validators.py` — authoritative validators; re-exports constants for older imports.
- `src/app/models/user.py`, `src/app/controllers/auth_controller.py` — registration cleaning, non-echo of password.
- `src/app/models/employer_profile.py`, `src/app/controllers/employer_profile_controller.py` — structured profile fields and legacy handling.
- `src/app/models/opportunity.py`, `src/app/controllers/opportunity_controller.py` — picker values, eligibility legacy, publish errors.
- `src/app/views/auth/`, `src/app/views/employer/` — reusable password field, dropdowns, skills picker.
- `src/app/static/js/password_toggle.js`, `src/app/static/js/skills_picker.js` — vanilla JS.
- `src/app/static/css/style.css`, `src/app/static/css/employer.css` — minimal additions using existing tokens.
- `src/database/migrations/003_employer_profile_city_country_type.sql`, `src/database/schema.sql`, `src/database/seed.sql` (consolidated in Phase 5).
- `tests/test_input_validation.py`, `tests/test_auth.py`, `tests/test_employer_opportunities.py` and shared password fixtures in `tests/conftest.py`.
