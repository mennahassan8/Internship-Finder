# Using authentication in your module (Rozina – FR-01 to FR-04)

## 1. Protect your routes
```python
from ..services.auth_service import login_required, role_required

@cv_bp.route("/cv")
@role_required("student")          # only students; guests -> login page, others -> 403
def show_cv(): ...

@opportunity_bp.route("/employer/opportunities")
@role_required("employer")
def list_opportunities(): ...

@search_bp.route("/opportunities")
def search(): ...                  # public page: no decorator
```

## 2. Who is signed in? (Flask `session`)
| Key | Example | Meaning |
|---|---|---|
| `session["user_id"]` | `2` | `users.user_id` |
| `session["role"]` | `"student"` | `student`, `employer` or `admin` |
| `session["full_name"]` | `"Maya Chen"` | for greetings in views |

The account is re-checked on every request: if the administrator suspends or deletes it,
the session ends at once, and a role change applies on the next page.

To get the full `User` object (email, role, status):
```python
from ..services.auth_service import current_user

user = current_user()            # None for guests
```

## 3. Every POST form needs a CSRF token
Put this line inside every `<form method="post">`:
```html
<input type="hidden" name="csrf_token" value="{{ csrf_token() }}">
```
A POST without it gets a 400 "form expired" page. `base.html` also adds the token
automatically to forms that forget it, but write it yourself so the form works without JavaScript.
For `fetch()` calls, send the header `X-CSRF-Token` with the value of
`document.querySelector('meta[name="csrf-token"]').content`.
In tests, switch it off with `app.config["CSRF_ENABLED"] = False`.

## 4. Get the signed-in student's profile (Menna)
```python
from ..models.student_profile import StudentProfile

profile = StudentProfile.get_or_create(session["user_id"])
profile.student_profile_id      # use this for cvs / applications foreign keys
```

## 5. Route (endpoint) names already used
| Endpoint | URL |
|---|---|
| `main.landing` | `/` |
| `main.home` | `/home` (sends each role to its home page) |
| `auth.register` / `auth.login` | `/register`, `/login` |
| `auth.logout` | `POST /logout` |
| `student.dashboard` | `/student/dashboard` |
| `student.show_profile` / `student.save_profile` | `/student/profile` |

The navigation bar and pages turn on links automatically when these endpoints exist:
- `search.search` (Nehal) – "Explore" link, landing search box, "Browse opportunities" button
- `application.history` (Menna) – "View all" on the student dashboard
- `cv.upload_cv` (Menna) – hides the "No CV uploaded" placeholder on the profile page

## 6. Plug into Rozina's pages
- **CV card (Menna):** create `src/app/views/cv/_cv_card.html`; it appears in "Your CV" on the profile page.
- **Dashboard applications (Menna):** tell Rozina the function that returns a student's
  applications (title, status, updated date) and she connects it in `student.dashboard`.
- **Employer profile (Fedaa):** registration needs a function such as
  `EmployerProfile.create_pending(user_id, organization_name)`; Rozina calls it after an employer registers.

## 7. Register your controller
In `src/app/__init__.py`, next to the others:
```python
from .controllers.cv_controller import cv_bp
app.register_blueprint(cv_bp)
```

## 8. Shared styles
Use the classes in `static/css/style.css`: `card`, `field`, `btn`, `btn-block`, `eyebrow`,
`page-title`, `page-subtitle`, `empty-state`, and status badges
`badge-submitted`, `badge-under_review`, `badge-shortlisted`, `badge-accepted`, `badge-rejected`.

## 9. Check your pages
`tests/test_integration.py` shows the expected behaviour with stand-in modules:
guests are sent to login, each role reaches only its own pages (others get 403), and
public pages stay open. Copy that pattern for your own routes.
