# Database migrations

Run these **after** `schema.sql` on a database that already exists. Every script is
idempotent, so it is safe to run it again (including on a freshly created database).

In PowerShell, from the project root:

```powershell
Get-Content src\database\migrations\001_employer_profile_fields.sql | mysql -u root -p
```

| Script | Purpose |
|---|---|
| `001_employer_profile_fields.sql` | Adds `employer_profiles.website` and `employer_profiles.organization_size` (FR-07). |
| `002_cv_applications.sql` | Adds `cvs`, `applications`, and `application_status_history` tables (FR-05, FR-06, FR-19, FR-20). |
| `003_employer_profile_city_country_type.sql` | Adds `city`, `country`, and `organization_type` columns and backfills from `location`. |
| `003_saved_opportunities.sql` | Adds student-owned saved opportunities and duplicate prevention (FR-17, FR-18). Requires `student_profiles` and `opportunities`. |
| `004_search_indexes.sql` | Adds search indexes and a FULLTEXT index used by NFR-01. Requires MySQL 8 and the opportunity/employer tables. |
| `005_interviews.sql` | Adds the `interviews` table with `replaces_interview_id` history tracking (FR-23, FR-24). |
| `006_reports_and_report_fk.sql` | Adds `reports` table, `fk_moderation_report` FK on `moderation_actions`, and `hidden` listing status (FR-27, FR-28). |
| `007_interviews_replaces_column.sql` | Adds `interviews.replaces_interview_id` to databases that created the table before FR-24. |
| `008_application_withdrawal.sql` | Adds the terminal `withdrawn` application status for FR-31. |


For an existing database, review the migration SQL and confirm the database/schema
target before applying. Run migrations in numeric order after the base tables they
reference exist. Do not apply the performance seed to a shared or production database.
