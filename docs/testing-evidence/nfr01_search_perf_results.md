# NFR-01 Search Performance Test Evidence

- **Timestamp (UTC):** 2026-12-17T15:06:50.129192+00:00
- **Mode:** `http`
- **Dataset:** 1000 open published opportunities across 100 employers
- **Pass Criterion:** ≥ 95% of 30 requests return HTTP 200 within 2.0s

## Summary

| Run | Passed (< 2.0s) | % Under 2.0s | Min (s) | Mean (s) | Median (s) | P95 (s) | Max (s) | Result |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| Cold | 30/30 | 100.0% | 0.0058 | 0.0156 | 0.0100 | 0.0309 | 0.0683 | PASS |
| Warm | 30/30 | 100.0% | 0.0064 | 0.0158 | 0.0106 | 0.0334 | 0.0422 | PASS |

## Individual Search Measurements (30 Requests)

| # | Category | Term | Cold Status | Cold Time (s) | Warm Status | Warm Time (s) | Result |
|---:|---|---|---:|---:|---:|---:|---|
| 1 | title | `software` | 200 | 0.0683 | 200 | 0.0089 | PASS |
| 2 | title | `data analyst` | 200 | 0.0110 | 200 | 0.0334 | PASS |
| 3 | title | `marketing` | 200 | 0.0210 | 200 | 0.0219 | PASS |
| 4 | title | `intern` | 200 | 0.0099 | 200 | 0.0302 | PASS |
| 5 | title | `engineer` | 200 | 0.0081 | 200 | 0.0179 | PASS |
| 6 | title | `design` | 200 | 0.0101 | 200 | 0.0072 | PASS |
| 7 | title | `research` | 200 | 0.0072 | 200 | 0.0095 | PASS |
| 8 | title | `finance` | 200 | 0.0089 | 200 | 0.0167 | PASS |
| 9 | title | `support` | 200 | 0.0080 | 200 | 0.0071 | PASS |
| 10 | title | `python` | 200 | 0.0097 | 200 | 0.0086 | PASS |
| 11 | employer | `Vodafone` | 200 | 0.0197 | 200 | 0.0064 | PASS |
| 12 | employer | `Orange` | 200 | 0.0065 | 200 | 0.0089 | PASS |
| 13 | employer | `Zewail` | 200 | 0.0269 | 200 | 0.0067 | PASS |
| 14 | employer | `Microsoft` | 200 | 0.0058 | 200 | 0.0422 | PASS |
| 15 | employer | `Bank` | 200 | 0.0081 | 200 | 0.0184 | PASS |
| 16 | employer | `Tech` | 200 | 0.0159 | 200 | 0.0067 | PASS |
| 17 | employer | `Labs` | 200 | 0.0181 | 200 | 0.0094 | PASS |
| 18 | employer | `Consulting` | 200 | 0.0061 | 200 | 0.0069 | PASS |
| 19 | skill | `python` | 200 | 0.0293 | 200 | 0.0096 | PASS |
| 20 | skill | `sql` | 200 | 0.0068 | 200 | 0.0072 | PASS |
| 21 | skill | `excel` | 200 | 0.0089 | 200 | 0.0249 | PASS |
| 22 | skill | `communication` | 200 | 0.0191 | 200 | 0.0174 | PASS |
| 23 | skill | `java` | 200 | 0.0084 | 200 | 0.0316 | PASS |
| 24 | skill | `figma` | 200 | 0.0074 | 200 | 0.0076 | PASS |
| 25 | skill | `flask` | 200 | 0.0309 | 200 | 0.0280 | PASS |
| 26 | skill | `machine learning` | 200 | 0.0162 | 200 | 0.0165 | PASS |
| 27 | deadline | `2026-12-31` | 200 | 0.0065 | 200 | 0.0169 | PASS |
| 28 | deadline | `2027-01-31` | 200 | 0.0289 | 200 | 0.0075 | PASS |
| 29 | deadline | `2027-03-01` | 200 | 0.0209 | 200 | 0.0283 | PASS |
| 30 | deadline | `2027-06-30` | 200 | 0.0162 | 200 | 0.0117 | PASS |
