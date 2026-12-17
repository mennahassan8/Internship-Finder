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
| `004_reports_and_report_fk.sql` | Adds `reports` table, `fk_moderation_report` FK on `moderation_actions`, and `hidden` listing status (FR-27, FR-28). |
