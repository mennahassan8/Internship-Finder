# Input constraints (Rozina — FR-01 to FR-04, FR-08, FR-29)

Server-side rules live in `src/app/utils/validators.py` and the limits in `src/app/utils/constants.py`, next to Fedaa's rules, so both share one source of truth. Templates read the same limits through `validation.*`. Invalid input returns HTTP 400 (profile) or an error message (admin) and saves nothing.

## Student profile (`/student/profile`, FR-04)

| Field | Required | Rule |
|---|---|---|
| Full name | Yes | Same rule as registration: 2–60 characters, letters/spaces/`' . -` only, no digits. |
| University | Yes | 2–100 characters; letters, digits, spaces, `& . , ' - ( )`; more letters than digits; no `<` `>`; spaces trimmed and collapsed. |
| Program | Yes | Same rule as University. |
| Graduation year | Yes | 4 digits, between this year − 10 and this year + 6 (2016–2032 in 2026). HTML `type=number` with `min`/`max`. |
| Skills | No | Comma-separated, up to 20 skills, each 2–40 characters (`+ # . / -` allowed, e.g. C++, C#, .NET). Duplicates removed, known skills get their standard spelling (`python` → `Python`). |
| Career interests | No | If filled: 3–500 characters, plain text, must contain a letter. |
| About you | No | If filled: 10–1500 characters, at least 3 words, same meaningful-text check Fedaa uses (blocks keyboard mashing such as `asdfgh qwerty`). |

## Login (FR-02)

Email longer than 120 characters or password longer than 128 characters is refused with the usual "Invalid email or password." without looking up the user or running the password hash (stops very long inputs from slowing the server).

## Admin (FR-08, FR-29)

| Input | Rule |
|---|---|
| Rejection reason | Optional; at most 255 characters; plain text (no `<` `>`); must contain words, not only numbers/symbols; spaces collapsed. An invalid reason cancels the whole decision. |
| Account search `q` | Trimmed, control characters removed, cut to 100 characters; HTML `maxlength=100`. |

## Database fix found while testing

`schema.sql` now also creates `saved_opportunities` and the search indexes from Nehal's migrations 003/004. Without them a fresh database (and Docker) returned 500 on keyword or skill search and on the saved page. The added SQL is safe to run more than once.

## Tests

`tests/test_input_constraints.py` (22 tests) covers every rule above. Full suite: 335 passed.
