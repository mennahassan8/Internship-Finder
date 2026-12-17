# Testing Evidence: NFR-04 (Reliability & Data Integrity) and NFR-05 (Privacy & File Validation)

**Team 05 — Internship & Career Portal (ICP)**
**Verified by:** Menna Hassan (`202400939`)

---

## 1. NFR-04 — Reliability & Data Integrity (Duplicate Application Prevention)

**Requirement:** A successful application is stored exactly once, even if the user double-clicks **Submit** or refreshes/re-posts after sending.

### Controls Implemented
1. **Database constraint:** `UNIQUE KEY uq_applications_student_opportunity (student_profile_id, opportunity_id)` on `applications` ([schema.sql](../../src/database/schema.sql)).
2. **Application model guard:** `Application.validate_submission()` checks `Application.exists(student_profile_id, opportunity_id)`, and `Application.create()` catches `pymysql.err.IntegrityError` and raises `DuplicateApplicationError` after rolling back.
3. **UI / PRG pattern:** `apply.html` disables the submit button on submit, and `ApplicationController` redirects via HTTP 302 (`POST -> Redirect -> GET`) to `/student/applications/<id>`.

### Verification Cases & Observed Results

| Case | Test / Method | Expected | Result |
|---|---|---|---|
| Submit valid application once | `tests/test_cv_applications.py::test_apply_creates_single_record_and_initial_history_prevents_duplicate` | 1 `Application` row (`submitted`) + 1 initial `ApplicationStatusHistory` row | **PASS** |
| Repeat POST / double-submit to same opportunity | `tests/test_cv_applications.py::test_apply_creates_single_record_and_initial_history_prevents_duplicate` | HTTP 400 (`"You have already applied to this opportunity."`); total `applications` count stays `1` | **PASS** |
| Atomic status transition & history audit | `tests/test_status_interviews.py::test_valid_status_transition_sequence_records_history_and_notifies` | Status transitions only along allowed edges; invalid/terminal transitions return HTTP 400 with 0 extra history rows | **PASS** |

---

## 2. NFR-05 — Privacy & File Validation (CVs, Applications, Interviews)

**Requirement:** CVs, application details, and notifications are visible only to their owner and to employers authorized for that application. Uploads enforce PDF type and 5 MB (`5,242,880` bytes) limit.

### Controls Implemented
1. **Private storage outside `static/`:** Uploaded PDFs are saved to `uploads/cv/<student_profile_id>/<cv_id>.pdf` (never under `src/app/static/`), using `cv_id` instead of user-supplied filenames, with `os.path.commonpath` path-traversal validation in `CV.resolve_disk_path()`.
2. **Strict PDF & size validation:** `CV.validate()` enforces `.pdf` extension, allowed PDF MIME types, `%PDF-` magic header bytes, and `1 <= size <= 5,242,880` bytes (plus `CHECK (file_size_bytes > 0 AND file_size_bytes <= 5242880)` in MySQL).
3. **Authorized serving:** `CVController.download_cv()` serves files with `X-Content-Type-Options: nosniff` only to the owning student or an employer who owns an opportunity with an application referencing that `cv_id`.
4. **Application & interview privacy:** `Application.find_detail_for_student()` scopes by `student_profile_id`; `ApplicantReviewController` and `InterviewController` scope by `employer_profile_id`.

### Verification Cases & Observed Results

| Case | Test / Method | Expected | Result |
|---|---|---|---|
| Valid PDF up to 5 MB (including exact 5,242,880 B) | `tests/test_cv_applications.py::test_cv_validate_accepts_valid_pdf_up_to_5mb` | Accepted; stored outside `static/` | **PASS** |
| Non-PDF extension, wrong MIME, fake `%PDF-` header, 0 B, > 5 MB | `tests/test_cv_applications.py::test_cv_validate_rejects_bad_inputs`, `test_invalid_cv_upload_keeps_existing_cv`, `test_oversized_cv_upload_is_rejected_and_keeps_existing_cv` | Rejected (HTTP 400); previous active CV preserved | **PASS** |
| Replace / remove CV preserves past applications | `tests/test_cv_applications.py::test_replace_and_remove_cv_preserves_submitted_applications` | Submitted application keeps original `cv_id` | **PASS** |
| Authorized vs unauthorized CV download | `tests/test_cv_applications.py::test_cv_download_access_control` | Owner student (200) & reviewing employer (200); other student (403); unrelated employer (403); guest (302 to `/login`) | **PASS** |
| Cross-student application detail & cross-employer interview access | `test_application_history_empty_state_and_detail_privacy`, `test_student_and_other_employer_cannot_access_interview_routes` | Other student gets 404; other employer gets 404; student on interview routes gets 403 | **PASS** |

**Command executed:** `.\venv\Scripts\pytest.exe -v tests\test_cv_applications.py tests\test_status_interviews.py` — **28 passed** (part of full suite **363 passed**).
