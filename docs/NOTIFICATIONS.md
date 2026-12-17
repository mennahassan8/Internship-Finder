# Notifications (FR-25, FR-26) – how to send one

Owner: Rozina. Every module that must notify a user calls one function:

```python
from ..services.notification_service import notify

notify(user_id, "application_status", "Your application for Data Analyst Intern was Shortlisted.")
```

- `user_id`: the **recipient** (`users.user_id`), not the person doing the action.
- `notification_type`: one of the types below. Any other value raises `UnknownNotificationType`.
- `message`: plain text shown in the notification center (cut to 255 characters).

## Types and who sends them

| Type | When (FR-25) | Recipient | Sent by |
|---|---|---|---|
| `application_submitted` | A student submits an application | The employer who owns the listing | Menna (FR-19) |
| `application_status` | An application status changes | The student | Menna (FR-22) |
| `interview_scheduled` | An interview is scheduled | The student | Menna (FR-23) |
| `interview_changed` | An interview is rescheduled | The student | Menna (FR-24) |
| `interview_cancelled` | An interview is cancelled | The student | Menna (FR-24) |
| `employer_approved` | An administrator approves an employer | The employer | Rozina (FR-08) |
| `employer_rejected` | An administrator rejects an employer | The employer | Rozina (FR-08) |
| `listing_hidden` | An administrator hides a listing | The employer who owns it | Fedaa (FR-28) |

## Database
Table `notifications` is in `src/database/schema.sql`. If your local database was created
before it existed, run `schema.sql` again (it only adds missing tables).

## Pages
- `GET /notifications/` – notification center (any signed-in user), unread first.
- `POST /notifications/<id>/read` – mark one as read (only the recipient).
- `POST /notifications/read-all` – mark all as read.
The navigation bar shows the unread count next to **Notifications**.

## Tests
`tests/conftest.py` already fakes the `Notification` model, so `notify()` works in tests:
check `fake_db["notifications"]` after your route runs.
