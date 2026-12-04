# Employer Opportunities — handoff for Nehal and Menna

Fedaa's module (FR-07, FR-09, FR-10, FR-11) on branch
`feature/employer-opportunities`. This note lists the public helpers and fields
the search/details and applications modules should use. Do not read the
`opportunities` table directly without the filters below — drafts must never be
public.

## Search (Nehal)

Use:

```python
from app.models.opportunity import Opportunity

results = Opportunity.list_published()
```

Returns a list of:

```python
{
    "opportunity": Opportunity,   # object, attribute access
    "organization": {             # public organization profile
        "employer_profile_id": int,
        "organization_name": str,
        "description": str,
        "industry": str,
        "location": str,
        "website": str,
        "organization_size": str,
        "contact_email": str,
        "contact_phone": str,
    },
}
```

The query already applies the search rules:

- `status = 'published'`
- `deadline >= CURDATE()`

It excludes `draft`, `closed`, `archived` and `hidden`, and never returns a
listing whose deadline has passed. Drafts must never appear in search
(FR-09/FR-11). If you add filters (type, location, skills), add them on top of
this list or extend the SQL in `list_published()` — keep the status/deadline
conditions.

## Details page (Nehal, FR-16)

Use:

```python
result = Opportunity.find_public(opportunity_id)
if result is None:
    abort(404)
opp = result["opportunity"]
org = result["organization"]
```

- Returns `None` for drafts, archived and hidden listings (typing the URL must
  not expose a draft).
- **Does** return published, closed and expired listings so the details page can
  show `Closed`/expired status with **no active Apply button** (FR-16).
- Use `opp.is_open()` to decide whether Apply is active:
  `True` only when `status == 'published'` and `deadline >= today`.

## Status and label helpers

Values: `draft`, `published`, `closed`, `archived`, `hidden`.

```python
opp.status_label()        # "Draft", "Published", "Closed", "Archived", "Hidden"
opp.status_badge_class()  # existing badge class, consistent across pages
opp.type_label()          # "Internship", "Full-time", ...
opp.remote_label()        # "On-site", "Remote", "Hybrid"
opp.deadline_display()    # "04 Jan 2027"
```

Please reuse these labels on search/details cards so status wording matches the
employer pages (SRS 3.5.1).

## Opportunity fields

`opportunity_id`, `employer_profile_id`, `title`, `description`, `type`,
`location`, `remote_status`, `required_skills`, `eligibility`,
`application_instructions`, `deadline`, `status`, `published_at`, `created_at`,
`updated_at`.

- `type` ∈ `internship`, `full_time`, `part_time`, `training`, `other`
- `remote_status` ∈ `on_site`, `remote`, `hybrid`
- `deadline` is a `datetime.date` (or `None` on an incomplete draft)
- `published_at` is set once at publish time and is not changed by edits

## Applications (Menna)

- Foreign key to use: `opportunities.opportunity_id` — do not use
  `employer_profile_id` as the listing key.
- Editing a listing only updates content columns. It does **not** change
  `status`, `published_at`, and it does not write to any application table, so
  existing applications stay attached and unchanged (FR-10).
- Closing a listing (`status = 'closed'`) or letting its deadline pass must not
  delete applications. The details page should keep showing the listing with
  closed/expired status and an inactive Apply button (FR-16).
- Before accepting an application, check that the listing is still open:
  `Opportunity.find_by_id(opportunity_id)` then `opp.is_open()`.

## FR-29 (suspended employers)

Authentication already clears the session of a suspended user on every request
(`auth_service.load_current_user`), so a suspended employer cannot reach the
employer pages or POST publish/edit. The employer module also re-checks
ownership on every action server-side:

- `GET/POST /employer/listings/<id>/edit` → 404 if the listing belongs to
  another employer
- `POST /employer/listings/<id>/publish` → blocked unless the caller owns it,
  the profile is `approved`, and the listing is a `draft`

## Route names (for `url_for`)

| Endpoint | URL |
|---|---|
| `employer_profile.show_profile` / `save_profile` | `/employer/profile` |
| `opportunity.listing_manager` | `/employer/listings` |
| `opportunity.new_listing` / `create_listing` | `/employer/listings/new` |
| `opportunity.edit_listing` / `update_listing` | `/employer/listings/<id>/edit` |
| `opportunity.publish_listing` | `/employer/listings/<id>/publish` (POST) |
| `opportunity.close_listing` | `/employer/listings/<id>/close` (POST) |
| `opportunity.archive_listing` | `/employer/listings/<id>/archive` (POST) |

## Quick verification

```powershell
.\venv\Scripts\python.exe -m pytest tests\test_employer_opportunities.py -q
```

Manual:

1. Sign in as `hr@brightworks.com` / `Password123`.
2. `/employer/listings` shows 3 published listings and 1 draft.
3. Publish the draft only after filling every field and a future deadline.
4. Sign out, then try to open a draft's edit URL while signed out — you must be
   sent to login.
5. Search (once Nehal's page exists) must show only the 3 published, open
   listings, with the Brightworks organization block.
