# Phase 5 Live Demo Script — Internship & Career Portal (ICP)

**Team 05:** Rozina Ahmed, Fedaa Attia, Nehal Sallam, Menna Hassan

## Pre-Demo Checklist
- Container/app running at `http://127.0.0.1:5000` (`docker compose up -d` or `.\venv\Scripts\python.exe src\run.py`).
- Database seeded (`schema.sql` + `seed.sql` + `seed_employer.sql` + `seed_cv_applications.sql`).
- Sample PDF file ready (`sample_cv.pdf`, < 5 MB) and one non-PDF file (`notes.txt`) for negative validation demo.

---

## Step 1: Guest Discovery (Nehal — FR-14, FR-15, FR-16)
1. Open `http://127.0.0.1:5000/` as a Guest.
2. Search for `Python` from the landing search bar -> lands on `/opportunities`.
3. Filter by **Type: Internship** and sort by **Deadline** -> click **Clear filters**.
4. Open **Software Engineering Intern** -> show description, eligibility, Brightworks organization info, and the **Log in to apply** prompt (guest cannot apply).

## Step 2: Student Profile, CV Management & Saved Opportunities (Rozina & Menna & Nehal — FR-01..06, FR-17, FR-18)
1. Sign in as `maya@university.edu` / `Password123`.
2. Open **Profile** (`/student/profile`) -> show profile strength and **Your CV** card.
3. Attempt to upload `notes.txt` -> show inline validation error (**PDF only, max 5 MB**).
4. Upload `sample_cv.pdf` -> confirm CV appears with size & **View PDF** link.
5. On `/opportunities`, click **Save** on a listing -> view `/student/saved` and show duplicate save prevention.

## Step 3: Apply to Opportunity & Application History (Menna — FR-19, FR-20, NFR-04)
1. Open **Software Engineering Intern** -> click **Apply**.
2. Confirm profile, active CV, add a cover message, tick the eligibility checkbox, and click **Submit application**.
3. Show the redirected Application Detail page (`/student/applications/<id>`) with status **Submitted** and the first **Status timeline** entry.
4. Re-open the apply URL for the same opportunity -> show **Already applied** guard (NFR-04).

## Step 4: Employer Review, Status Transitions & Interviews (Nehal & Menna — FR-07, FR-09..13, FR-21..24)
1. Sign out and sign in as `hr@brightworks.com` / `Password123`.
2. Open **My listings** (`/employer/listings`) -> click **View applicants** on **Software Engineering Intern**.
3. Filter/sort applicants, open Maya Chen's application, and click **View / Download PDF** (NFR-05 authorized employer download).
4. Update status: `Submitted` -> `Under Review` (with note) -> `Shortlisted`.
5. Click **Schedule interview** -> enter a future date/time, **Online**, and a meeting link -> submit.
6. Click **Reschedule** on the scheduled interview -> pick a new future date/time -> show the old row marked **Rescheduled** and the new row **Scheduled**.

## Step 5: Student Notifications & Updated Timeline (Rozina & Menna — FR-20, FR-25, FR-26)
1. Sign in as `maya@university.edu` -> open **Notifications** (`/notifications`) showing unread status & interview alerts; mark as read.
2. Open **Applications** (`/student/applications`) -> open the application detail -> show the full status timeline and updated interview details.

## Step 6: Moderation & Admin Controls (Fedaa & Rozina — FR-08, FR-27, FR-28, FR-29)
1. Report a listing from its details page (`/opportunities/<id>/report`).
2. Sign in as `admin@icp.edu` / `Password123` -> review **Pending Employers** (`/admin/employers`), **Moderation Queue** (`/admin/reports`), and **Accounts** (`/admin/accounts`).

## Step 7: Automated Verification Summary
- Show `pytest -v` passing all unit & integration tests and green GitHub Actions CI (`tests` + `docker` build & verify).
