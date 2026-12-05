# Internship & Career Portal (ICP)

A university internship and career portal built with Flask 3, PyMySQL (raw SQL)
and server-rendered Jinja templates. The code follows MVC:

- `src/app/models/` — database access and validation
- `src/app/controllers/` — blueprints and routes
- `src/app/views/` — Jinja templates
- `src/app/static/` — CSS
- `src/database/` — schema, migrations and seed data
- `tests/` — pytest suite (in-memory stand-ins, no live database needed)

## Requirements

- Python 3.10+
- MySQL 8
- Windows PowerShell examples below (the commands also work on macOS/Linux with
  the matching `python`/`mysql` paths)

## Setup

```powershell
python -m venv venv
.\venv\Scripts\activate
pip install -r requirements.txt
```

Copy `.env.example` to `.env` (or create `.env`) and set your MySQL credentials:

```dotenv
SECRET_KEY=change-me
DB_HOST=localhost
DB_PORT=3306
DB_USER=root
DB_PASSWORD=your_mysql_password
DB_NAME=icp_db
```

> If MySQL 8 rejects the connection with
> `'cryptography' package is required for sha256_password or caching_sha2_password`,
> either install `cryptography` or switch the MySQL user to
> `mysql_native_password`:
>
> ```sql
> ALTER USER 'root'@'localhost' IDENTIFIED WITH mysql_native_password BY 'your_password';
> FLUSH PRIVILEGES;
> ```

## Database

Create the schema and load the demo data:

```powershell
$mysql = "C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe"

Get-Content src\database\schema.sql | & $mysql -u root -p
Get-Content src\database\seed.sql | & $mysql -u root -p
Get-Content src\database\seed_employer.sql | & $mysql -u root -p
Get-Content src\database\seed_cv_applications.sql | & $mysql -u root -p
```

`seed_employer.sql` adds two employer profiles (Brightworks = approved,
NileTech = pending), three published listings and one draft. `seed_cv_applications.sql`
adds a sample application and status timeline for `omar@university.edu`. All seed files
are safe to run more than once.

For an existing database from an earlier phase, run the idempotent migrations:

```powershell
Get-Content src\database\migrations\001_employer_profile_fields.sql | & $mysql -u root -p
Get-Content src\database\migrations\002_cv_applications.sql | & $mysql -u root -p
```

### Demo accounts

| Role | Email | Password |
|---|---|---|
| Admin | `admin@icp.edu` | `Password123` |
| Student | `maya@university.edu` | `Password123` |
| Student (suspended) | `laila@university.edu` | `Password123` |
| Employer (approved) | `hr@brightworks.com` | `Password123` |
| Employer (pending) | `jobs@niletech.com` | `Password123` |

## Run

```powershell
.\venv\Scripts\python.exe src\run.py
```

Open <http://127.0.0.1:5000>.

## Employer opportunities module (FR-07, FR-09, FR-10, FR-11)

Sign in as an employer, then use:

| Page | URL |
|---|---|
| Organization profile | `/employer/profile` |
| Listing manager | `/employer/listings` |
| New listing editor | `/employer/listings/new` |
| Edit listing | `/employer/listings/<id>/edit` |
| Publish (POST) | `/employer/listings/<id>/publish` |
| Close (POST) | `/employer/listings/<id>/close` |
| Archive (POST) | `/employer/listings/<id>/archive` |

Rules implemented:

- **FR-07** — name, description, industry, location and contact email are
  required; website, phone and organization size are optional. Inline errors
  are returned with HTTP 400, and the approval status never changes when a
  profile is edited.
- **FR-09** — only a non-blank title is required to save a draft. Drafts are
  never part of the public query.
- **FR-10** — only drafts and published listings can be edited. Past deadlines
  are rejected with the old values kept. Editing never changes status,
  `published_at` or applications.
- **FR-11** — only an approved employer can publish, only from `draft`, and only
  when every FR-09 field is filled and the deadline is in the future.

Public helpers for the search and details pages live in
`src/app/models/opportunity.py`; see `docs/EMPLOYER_HANDOFF.md`.

## CV management & applications module (FR-05, FR-06, FR-19, FR-20)

Sign in as a student (e.g. `maya@university.edu` / `Password123`), then use:

| Page | URL |
|---|---|
| Profile & CV card | `/student/profile` |
| CV management | `/student/cv` |
| Open opportunities | `/student/applications/opportunities` |
| Apply confirmation | `/student/applications/apply/<opportunity_id>` |
| Application history | `/student/applications` |
| Application detail & timeline | `/student/applications/<application_id>` |

Rules implemented:

- **FR-05 & FR-06** — PDF-only uploads up to 5 MB stored outside `static/`
  (`uploads/cv/<student_profile_id>/<cv_id>.pdf`) and served via access-controlled
  `/student/cv/<cv_id>/download`. Replacing or removing the active CV never affects
  previously submitted applications.
- **FR-19** — Submitting an application checks that the opportunity is published and
  open, the student profile is complete, an active CV exists, eligibility is confirmed,
  and no duplicate `(student_profile_id, opportunity_id)` exists, then creates the
  `Application` and initial `ApplicationStatusHistory` row atomically.
- **FR-20** — Lists applications with status badges and provides chronological status
  timeline, attached CV download, cover message, and interview details.

## Tests

The suite uses in-memory stand-ins and does not touch MySQL:

```powershell
.\venv\Scripts\python.exe -m pytest -q
```

Run only the CV & applications module tests:

```powershell
.\venv\Scripts\python.exe -m pytest tests\test_cv_applications.py -q
```

Run only the employer module tests:

```powershell
.\venv\Scripts\python.exe -m pytest tests\test_employer_opportunities.py -q
```
