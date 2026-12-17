# NFR-02 Security and access control – test evidence

**Requirement (SRS):** the server enforces role and ownership checks for the four roles (Guest,
Student, Employer, Administrator): a student cannot publish, an employer cannot open another
employer's data, and only administrators reach admin functions. Passwords are stored hashed,
never in plain text.

**Pass criteria (SRS):** send direct requests as each role, including cross-user and
cross-employer access. Pass if every unauthorized request is denied with no protected data
returned, and the database shows no plain-text passwords.

**Result: PASS** · Tested by Rozina Ahmed · 16 Dec 2026

## 1. Automated tests – `tests/test_nfr02_security.py` (86 checks, all pass)

| What is checked | How | Result |
|---|---|---|
| Guests reach no protected page | 29 direct requests (GET and POST) to student, employer, admin and signed-in pages | All redirected to the login page |
| Each role is blocked from the other roles' pages | 48 requests: student → employer and admin pages, employer → student and admin pages, administrator → student and employer pages | All 403, and the response contains no account emails or admin content |
| A student cannot publish | `POST /employer/listings/1/publish` as a student | 403 |
| An employer cannot touch another employer's listing | Edit, publish, close and archive a listing owned by another organization | All 404, listing unchanged |
| A student cannot open another student's data | Another student's application detail and CV download | 404 and 403, no PDF returned |
| A CV is private to its owner and to employers the student applied to | CV download as an unrelated employer and as the administrator | 403, no PDF returned |
| A user cannot read or change another user's notifications | Notification center and `POST /notifications/1/read` as another user | Not listed, 404, still unread |
| A forged session cookie gives no access | Cookie claiming `role: admin`, signed with a wrong key | Ignored, redirected to login |
| Passwords are hashed | Every registered account and every account in `seed.sql` | All `scrypt:` hashes, no plain text in the seed file |

Run with: `pytest tests/test_nfr02_security.py -v`

## 2. Live test on MySQL – `docs/testing-evidence/nfr02_live_check.py`

Environment: Flask app on `http://127.0.0.1:5000`, MySQL with `schema.sql` and all seed files,
CSRF protection on. The script signs in as each demo account and sends the requests directly,
with a valid CSRF token, so only the role and ownership checks can stop them.

```
| Request | guest | student | employer | admin |
|---|---|---|---|---|
| GET /student/dashboard (Student dashboard) | denied: redirect to login | allowed | denied: 403 | denied: 403 |
| POST /student/profile (Student profile save) | denied: redirect to login | allowed | denied: 403 | denied: 403 |
| POST /applications (Apply to a listing) | denied: redirect to login | allowed | denied: 403 | denied: 403 |
| GET /employer/listings (Employer listings) | denied: redirect to login | denied: 403 | allowed | denied: 403 |
| POST /employer/listings/new (Create a listing) | denied: redirect to login | denied: 403 | allowed | denied: 403 |
| POST /employer/listings/1/publish (Publish a listing) | denied: redirect to login | denied: 403 | allowed | denied: 403 |
| GET /admin/employers (Pending employers) | denied: redirect to login | denied: 403 | denied: 403 | allowed |
| POST /admin/employers/2/approve (Approve an employer) | denied: redirect to login | denied: 403 | denied: 403 | allowed |
| GET /admin/accounts (Account management) | denied: redirect to login | denied: 403 | denied: 403 | allowed |
| POST /admin/accounts/2/suspend (Suspend an account) | denied: redirect to login | denied: 403 | denied: 403 | allowed |

PASS: every unauthorized request was denied.
```

After the run, the database was unchanged: the pending employer was still pending, Maya's account
was still active, and no moderation action had been recorded.

Run with: `pip install requests` then `python docs/testing-evidence/nfr02_live_check.py`
(the app must be running).

## 3. Passwords in the database

```sql
SELECT email, role, LEFT(password_hash, 30) AS stored_value,
       password_hash = 'Password123' AS is_plain_text
FROM users;
```

```
email	role	stored_value	is_plain_text
admin@icp.edu	admin	scrypt:32768:8:1$3Ulgm44WIszdB	0
maya@university.edu	student	scrypt:32768:8:1$3Ulgm44WIszdB	0
omar@university.edu	student	scrypt:32768:8:1$3Ulgm44WIszdB	0
laila@university.edu	student	scrypt:32768:8:1$3Ulgm44WIszdB	0
hr@brightworks.com	employer	scrypt:32768:8:1$3Ulgm44WIszdB	0
jobs@niletech.com	employer	scrypt:32768:8:1$3Ulgm44WIszdB	0
```

Every stored value is a salted scrypt hash produced by Werkzeug's `generate_password_hash`;
`is_plain_text` is 0 for every account.

## 4. Where the protection lives

| Protection | Code |
|---|---|
| Role checks on every protected route | `@login_required`, `@role_required(...)` in `src/app/services/auth_service.py` |
| Account re-checked on every request (suspended or deleted users lose the session) | `load_current_user()` in `auth_service.py` |
| CSRF token on every POST | `check_csrf()` in `auth_service.py`, token in every form |
| Ownership checks | `_owned_listing()` (opportunities), `download_cv()` (CVs), `Notification.find_for_user()` (notifications) |
| Signed session cookie, HttpOnly, SameSite=Lax | `SECRET_KEY` and cookie settings in `src/app/config.py` |
| Password hashing | `User.register()` with `generate_password_hash`, `User.authenticate()` with `check_password_hash` |
