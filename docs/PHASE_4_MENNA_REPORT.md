# Phase 4 Individual Contribution Report

**Project:** Internship & Career Portal  
**Contributor:** Menna  
**Contribution:** CV management and student applications  
**Requirements:** FR-05, FR-06, FR-19, FR-20  
**Branch reviewed:** `feature/cv-applications` (`befa380`)  
**Date:** 5 December 2026

## 1. Overview

This report documents Menna's CV management and student-application work as
implemented in the current `feature/cv-applications` branch. The feature lets
students maintain an active CV, browse open opportunities, submit applications,
and review application status and related details. The scope is identified in
the CV/application migration and the project README.

## 2. Implemented functionality

### CV management — FR-05 and FR-06

- Students can upload, replace, and remove an active CV through the student CV
  pages.
- Upload validation accepts PDF files only, rejects empty or malformed files,
  and enforces a 5 MB maximum. The filename is normalized before it is stored.
- CV files are stored under the configured upload directory, outside the
  publicly served `static/` directory. Database records retain the file
  metadata and storage reference.
- Replacing or removing the active CV does not change the CV already attached
  to a submitted application.
- Downloads require authentication and are limited to the owning student or an
  employer who owns an opportunity associated with an application using that
  CV. Other users are denied access.

### Applying to opportunities — FR-19

Before creating an application, the server verifies that the opportunity is
available and open, the student profile is complete, an active CV exists, the
student confirms eligibility, the cover message is within its length limit,
and the student has not already applied.

On successful submission, the application and its initial `submitted` status
history entry are written in one database transaction. A duplicate application
is also prevented by the database's unique student/opportunity constraint, in
addition to the application-level check.

### Application history and details — FR-20

Students can browse open opportunities, see which ones they have applied to,
review their application history, and open an individual application detail
page. The detail page presents the attached CV, cover message, status timeline,
opportunity information, and available interview details. Recent applications
and their statuses are also integrated with the student dashboard.

## 3. Data and integration

The implementation is registered through the Flask application and uses the
existing student profile, opportunity, and authentication components. The
database migration creates CV, application, and status-history tables with
foreign keys, status constraints, indexes, and a uniqueness constraint for
each student/opportunity pair. The project README documents the routes,
database setup, and demo workflow.

## 4. Verification

The focused test command was:

```powershell
.\venv\Scripts\python.exe -m pytest tests\test_cv_applications.py -q
```

**Result:** 13 tests passed.

The tests cover PDF validation and size boundaries, CV upload/replacement/
removal, preservation of previously submitted CVs, download permissions,
application eligibility and duplicate handling, status history, history and
detail privacy, suspended accounts, and CSRF protection.

These tests use in-memory stand-ins and do not connect to a live MySQL database.
Accordingly, the result verifies the focused automated test suite, not a
production database deployment or a manual browser acceptance test.

## 5. Conclusion

The current branch contains the documented CV management and student
application flows for FR-05, FR-06, FR-19, and FR-20. The focused automated
tests pass, including the main validation, access-control, persistence-flow,
and history cases covered by the suite.

## 6. Relevant implementation files

- `src/app/controllers/cv_controller.py`
- `src/app/controllers/application_controller.py`
- `src/app/models/cv.py`
- `src/app/models/application.py`
- `src/app/models/application_status_history.py`
- `src/app/views/cv/`
- `src/app/views/applications/`
- `src/database/migrations/002_cv_applications.sql`
- `tests/test_cv_applications.py`
