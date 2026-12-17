# NFR-03 Manual Usability Test Sheet

**Status: template only — tester results are intentionally blank and must be filled in during real sessions.**
No usability sessions have been run yet; do not report results until four real testers complete the sheet.

## Purpose

Verify that the three core ICP tasks can be completed unaided at both required viewports
(360 × 740 px mobile and 1280 × 800 px desktop), as required by NFR-03.

**Pass criterion (per task, per viewport):** at least **3 out of 4** testers complete the task
**without assistance**. Assistance means any hint from the facilitator (where to click, what to type,
what a field means). Reminders such as "keep going" or "please think aloud" are not assistance.

## Setup checklist (facilitator)

1. Fresh database: run `src/database/schema.sql` then `src/database/seed.sql` (both idempotent).
2. Start the app with `python src/run.py` and confirm <http://127.0.0.1:5000> loads.
3. Browsers: Chrome or Edge. Use DevTools device toolbar to set the viewport to **360 × 740**
   (mobile condition) and **1280 × 800** (desktop condition). Test both conditions for every tester
   or split testers evenly as noted below.
4. Accounts (all use password `Password123`):
   - Student: `maya@university.edu`
   - Employer (approved): `hr@brightworks.com`
5. Prepare a stopwatch and this sheet. Do **not** guide the tester unless they are blocked for
   more than 2 minutes; if you help, mark the attempt as "assisted" and note what was said.
6. Give each tester the task prompt below verbatim and record: completed unaided (Yes/No),
   time taken, and problems encountered.

## Tester roster (leave blank until real sessions)

| Tester | Age range (optional) | Prior ICP use? | Preferred device | Session date | Facilitator |
|---|---|---|---|---|---|
| T1 |  |  |  |  |  |
| T2 |  |  |  |  |  |
| T3 |  |  |  |  |  |
| T4 |  |  |  |  |  |

## Scenario 1 — Search and explore opportunities (student)

**Prompt to tester (verbatim):**
"Sign in as the student account. Find an internship in Cairo that is still open for applications
and open its details page. Then return to the results and show me how you would narrow the list to
internships only."

**Starting condition:** signed out; viewport set per session plan. Recording starts when the tester
clicks "Sign in".

| Tester | Viewport | Completed unaided? (Y/N) | Time (mm:ss) | Problems encountered / observations | Assistance given (if any) |
|---|---|---|---|---|---|
| T1 |  |  |  |  |  |
| T2 |  |  |  |  |  |
| T3 |  |  |  |  |  |
| T4 |  |  |  |  |  |

Result: ____ / 4 completed unaided → **PASS / FAIL** (criterion: ≥ 3 / 4)

## Scenario 2 — Application submission (student)

**Prompt to tester (verbatim):**
"Sign in as the student account. Open the *Software Engineering Intern* listing, start an application,
confirm the eligibility statement and try to submit it. Tell me what stops you or what happens next."

**Note:** the demo student (`maya@university.edu`) intentionally has no uploaded CV and no profile
completeness, so the page is expected to explain what is missing. Completion means the tester reaches
the application page and correctly identifies the required prerequisites or reaches a successful
submission if the account has been prepared with a CV and complete profile.

| Tester | Viewport | Completed unaided? (Y/N) | Time (mm:ss) | Problems encountered / observations | Assistance given (if any) |
|---|---|---|---|---|---|
| T1 |  |  |  |  |  |
| T2 |  |  |  |  |  |
| T3 |  |  |  |  |  |
| T4 |  |  |  |  |  |

Result: ____ / 4 completed unaided → **PASS / FAIL** (criterion: ≥ 3 / 4)

## Scenario 3 — Listing publishing (employer)

**Prompt to tester (verbatim):**
"Sign in as the employer account. Create a new internship listing with the title *Marketing Intern*,
fill in enough details to publish it, and publish it. Then show me where the published listing appears."

**Note:** the employer account `hr@brightworks.com` is approved and can publish. The editor requires
all publish fields (type, work arrangement, location or remote, description, 1–15 skills, eligibility,
future deadline). Completion means the listing ends in **Published** status in the listing manager.

| Tester | Viewport | Completed unaided? (Y/N) | Time (mm:ss) | Problems encountered / observations | Assistance given (if any) |
|---|---|---|---|---|---|
| T1 |  |  |  |  |  |
| T2 |  |  |  |  |  |
| T3 |  |  |  |  |  |
| T4 |  |  |  |  |  |

Result: ____ / 4 completed unaided → **PASS / FAIL** (criterion: ≥ 3 / 4)

## Session conditions and facilitator notes

- **Mobile condition:** 360 × 740 px. Record whether the tester discovered the hamburger menu,
  could open the skills picker, could read validation messages, and whether any content was cut off
  or required horizontal scrolling.
- **Desktop condition:** 1280 × 800 px. Record any confusion about navigation, labels, or button states.
- **Completion without assistance:** tick "N" as soon as the facilitator gives a hint that tells the
  tester what to do, where to click, or what to type.
- **Time taken:** wall-clock time from prompt to task completion or abandonment (2-minute block).
- **Problems encountered:** quote the tester's own words where possible; note screen/keyboard
  accessibility issues (focus order, unlabeled controls, unreadable contrast).

## Debrief questions (ask after all three scenarios)

1. Which screen felt hardest to use on the phone? Why?
2. Was anything cut off, overlapping, or too small to tap?
3. Did any error or success message not make sense?
4. Any other comments?

| Tester | Debrief notes |
|---|---|
| T1 |  |
| T2 |  |
| T3 |  |
| T4 |  |

## Overall summary (to be completed after real sessions)

| Scenario | Mobile unaided (of 4) | Desktop unaided (of 4) | Overall result |
|---|---|---|---|
| 1. Search and explore |  |  |  |
| 2. Application submission |  |  |  |
| 3. Listing publishing |  |  |  |

Facilitator signature: ______________________  Date: ____________
