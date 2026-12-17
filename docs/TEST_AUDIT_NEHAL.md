# Unit Test Audit — Assigned Features

## Test inventory

At the time of this audit, the `tests/` tree contains 155 distinct functions named
`test_*` across 12 test modules. Pytest parameterization can execute a function more
than once; the count here is distinct test functions, not collected test cases.

| Requirement | Test module | Distinct test functions | Coverage focus |
|---|---|---:|---|
| FR-17 / FR-18 | `tests/test_saved_opportunities.py` | 15 | student-only access, duplicate saves, safe redirects, unavailable opportunities, empty state, removal, ownership isolation, CSRF, SQL error handling |
| FR-21 | `tests/test_applicant_review.py` | 10 | role access, ownership, status filters, date sorting, empty state, applicant detail privacy, CV authorization, parameterized SQL |
| NFR-01 | `tests/test_search.py` | 8 | parameterized query construction, filters, sort, pagination bounds, result hydration, route parameters, closed detail behavior, 30-query benchmark plan and statistics |

The functional tests use the project's fake database/model fixtures. They do not
validate MySQL migration behavior or establish live performance. NFR-01 timing evidence
must be generated separately against a dedicated MySQL test database.
