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
