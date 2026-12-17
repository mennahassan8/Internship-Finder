# Nehal's Feature FAQ

## How can a student save an opportunity?

Sign in with a student account, browse opportunities, and select **Save opportunity**.
The action is available on the search results and opportunity detail pages for open,
published opportunities.

## Where are saved opportunities managed?

Open **Saved opportunities** from the student navigation. The page lists saved roles,
shows whether each remains available, and provides a Remove action. Closed, expired,
archived, or deleted opportunities cannot be newly saved; existing saved records can
still be removed.

## Can employers or guests manage saved opportunities?

No. The saved list and write routes require an authenticated student role. Save and
remove requests are POST requests protected by the application's CSRF check.

## How does an employer review applicants?

From the employer listing manager, choose **View applicants** for a listing. The
applicant list supports status filtering and submission-date sorting. Applicant detail
and CV download are restricted to the employer who owns the opportunity; the existing
authorized CV download route enforces that relationship.

## What is tested?

Automated tests cover saved-item ownership, duplicate handling, unavailable listings,
empty states, removal, CSRF, search query construction, applicant ownership, filtering,
sorting, detail privacy, and CV access. The project test suite uses mocked database
fixtures; it does not prove migrations or database-backed performance.

## Has NFR-01 performance been measured?

The benchmark script contains 30 search requests and collects query-plan/data-count
evidence against MySQL. A benchmark result is valid only after the script is run against
a dedicated MySQL test database with the reviewed indexes and seed dataset. No timing
should be claimed without its generated evidence files.
