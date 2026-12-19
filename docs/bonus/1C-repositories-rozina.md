# 1C Repository Pattern — User, Student Profile, Notification (Rozina)

Follows the team conventions in `src/app/repositories/README.md` and builds on Fedaa's `BaseRepository`.

## Repositories

| File | Class | Methods |
|---|---|---|
| `user_repository.py` | `UserRepository` | `get_by_id`, `find_by_email`, `email_exists`, `create`, `list_accounts`, `set_status`, `update_full_name`, `update_password` |
| `student_profile_repository.py` | `StudentProfileRepository` | `get_by_id`, `get_by_user_id`, `create_empty`, `get_or_create`, `update` |
| `notification_repository.py` | `NotificationRepository` | `create`, `list_for_user`, `unread_count`, `find_for_user`, `mark_read`, `mark_all_read` |

All SQL for these three tables now lives here, parameterized with `%s`. Reads return `User`, `StudentProfile` and `Notification` objects (or `None`); `list_accounts` returns plain display rows for the admin table. Writes commit by default and accept `commit=False` so a service can share one transaction (the moderation service already does this for notifications).

## What changed in the rest of the code

- **Models** (`user.py`, `student_profile.py`, `notification.py`) no longer contain SQL or import `get_db`. Their old static methods remain as one-line wrappers that call the repository, so teammates' controllers that still call `StudentProfile.get_or_create()` keep working.
- **My controllers and services now call repositories directly:** register/login, student profile, notification centre, account administration, `load_current_user`, `notify()` and the unread badge.
- **Connections** come from the 1D `DatabaseManager` through `BaseRepository`, one per request.
- **Tests:** `tests/conftest.py` maps the old model fakes to the new repository methods, so all existing tests still run against the in-memory fakes.

## Justification

- Controllers no longer know about SQL, so the storage could change (another database, caching) without touching them.
- Each repository can be tested with a fake connection, without Flask or MySQL.
- One place per table for queries makes reviews of SQL safety (parameters, owner checks like `AND user_id = %s`) easy.

## Trade-offs

- More files and one more layer to read through.
- During migration both the model wrappers and the repositories exist; the wrappers should be removed once every teammate's controller uses repositories.
- `list_accounts` returns dicts for the admin table instead of full `User` objects, to avoid loading password hashes into the page.

## Tests

`tests/test_user_profile_notification_repositories.py` (17 tests, fake connection): SQL and parameters, model conversion, password hashing, lowercase email, status validation, commit / `commit=False`, rollback on error, owner-only notification updates, and a check that the models contain no SQL.
`tests/test_test_database.py::test_repositories_against_real_mysql`: the three repositories end to end on the real MySQL test database.
