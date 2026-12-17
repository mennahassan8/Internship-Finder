# NFR-03 automated responsive layout check — results

- Run at: 2026-12-17 19:38:59
- Tool: Playwright + headless Chromium; real Flask app against a throwaway MySQL 8 database created from `schema.sql` + `seed.sql`
- Criterion per page/viewport: `HTTP 200` and `document.documentElement.scrollWidth <= window.innerWidth`
- Result: **18/18 page checks passed**; **3/3 interaction checks passed**

| Viewport | Page | Role | HTTP | scrollWidth | innerWidth | Result | Small tap targets (<40px) | Screenshot |
|---|---|---|---|---|---|---|---|---|
| 360x740 | 01-search-explore (`/opportunities`) | student | 200 | 360 | 360 | PASS | 0 | [01-search-explore.png](docs/testing-evidence/nfr03/screenshots/360x740/01-search-explore.png) |
| 360x740 | 02-opportunity-details (`/opportunities/1`) | student | 200 | 360 | 360 | PASS | 0 | [02-opportunity-details.png](docs/testing-evidence/nfr03/screenshots/360x740/02-opportunity-details.png) |
| 360x740 | 03-application-submission (`/student/applications/apply/1`) | student | 200 | 360 | 360 | PASS | 0 | [03-application-submission.png](docs/testing-evidence/nfr03/screenshots/360x740/03-application-submission.png) |
| 360x740 | 04-organization-profile (`/employer/profile`) | employer | 200 | 360 | 360 | PASS | 0 | [04-organization-profile.png](docs/testing-evidence/nfr03/screenshots/360x740/04-organization-profile.png) |
| 360x740 | 05-listing-editor (`/employer/listings/1/edit`) | employer | 200 | 360 | 360 | PASS | 0 | [05-listing-editor.png](docs/testing-evidence/nfr03/screenshots/360x740/05-listing-editor.png) |
| 360x740 | 06-employer-listing-manager (`/employer/listings`) | employer | 200 | 360 | 360 | PASS | 0 | [06-employer-listing-manager.png](docs/testing-evidence/nfr03/screenshots/360x740/06-employer-listing-manager.png) |
| 360x740 | 07-report-form (`/opportunities/2/report`) | student | 200 | 360 | 360 | PASS | 0 | [07-report-form.png](docs/testing-evidence/nfr03/screenshots/360x740/07-report-form.png) |
| 360x740 | 08-moderation-queue (`/admin/reports`) | admin | 200 | 360 | 360 | PASS | 0 | [08-moderation-queue.png](docs/testing-evidence/nfr03/screenshots/360x740/08-moderation-queue.png) |
| 360x740 | 09-moderation-detail (`/admin/reports/1`) | admin | 200 | 360 | 360 | PASS | 0 | [09-moderation-detail.png](docs/testing-evidence/nfr03/screenshots/360x740/09-moderation-detail.png) |
| 1280x800 | 01-search-explore (`/opportunities`) | student | 200 | 1280 | 1280 | PASS | 0 | [01-search-explore.png](docs/testing-evidence/nfr03/screenshots/1280x800/01-search-explore.png) |
| 1280x800 | 02-opportunity-details (`/opportunities/1`) | student | 200 | 1280 | 1280 | PASS | 0 | [02-opportunity-details.png](docs/testing-evidence/nfr03/screenshots/1280x800/02-opportunity-details.png) |
| 1280x800 | 03-application-submission (`/student/applications/apply/1`) | student | 200 | 1280 | 1280 | PASS | 0 | [03-application-submission.png](docs/testing-evidence/nfr03/screenshots/1280x800/03-application-submission.png) |
| 1280x800 | 04-organization-profile (`/employer/profile`) | employer | 200 | 1280 | 1280 | PASS | 0 | [04-organization-profile.png](docs/testing-evidence/nfr03/screenshots/1280x800/04-organization-profile.png) |
| 1280x800 | 05-listing-editor (`/employer/listings/1/edit`) | employer | 200 | 1280 | 1280 | PASS | 0 | [05-listing-editor.png](docs/testing-evidence/nfr03/screenshots/1280x800/05-listing-editor.png) |
| 1280x800 | 06-employer-listing-manager (`/employer/listings`) | employer | 200 | 1280 | 1280 | PASS | 0 | [06-employer-listing-manager.png](docs/testing-evidence/nfr03/screenshots/1280x800/06-employer-listing-manager.png) |
| 1280x800 | 07-report-form (`/opportunities/2/report`) | student | 200 | 1280 | 1280 | PASS | 0 | [07-report-form.png](docs/testing-evidence/nfr03/screenshots/1280x800/07-report-form.png) |
| 1280x800 | 08-moderation-queue (`/admin/reports`) | admin | 200 | 1280 | 1280 | PASS | 0 | [08-moderation-queue.png](docs/testing-evidence/nfr03/screenshots/1280x800/08-moderation-queue.png) |
| 1280x800 | 09-moderation-detail (`/admin/reports/1`) | admin | 200 | 1280 | 1280 | PASS | 0 | [09-moderation-detail.png](docs/testing-evidence/nfr03/screenshots/1280x800/09-moderation-detail.png) |

## Interaction checks (360x740)

- PASS — mobile navigation menu opens and closes — `{"open": {"expanded": "true", "visible": true}, "closed_hidden": true, "overflow": false, "offenders": []}`
- PASS — report form validation errors render without overflow at 360px — `{"field_errors": 1, "overflow": false, "offenders": []}`
- PASS — skills picker works on mobile (tap a skill + add custom skill) — `{"before": "Python, SQL, Git, Communication", "after": "SQL, Git, Communication, Django REST", "chips": 4, "overflow": false, "offenders": []}`
