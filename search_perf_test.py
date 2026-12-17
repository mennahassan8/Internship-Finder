"""Reproducible NFR-01 search performance benchmark and EXPLAIN collector.

Executes the 30 searches specified in Design Document Section 4.4.4 (Table 3)
against live MySQL (via HTTP or Flask test_client), records individual timings
for cold and warm runs, computes summary statistics (min, mean, median, p95,
max, % <= 2.0s), collects EXPLAIN output, and writes evidence files under
docs/testing-evidence/.
"""

import argparse
from datetime import datetime, timezone
import json
import math
import os
import statistics
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

import pymysql

PROJECT_ROOT = os.path.abspath(os.path.dirname(__file__))
SRC_DIR = os.path.join(PROJECT_ROOT, "src")
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

from app import create_app  # noqa: E402
from app.config import Config  # noqa: E402
from app.models.opportunity import Opportunity  # noqa: E402

THRESHOLD_SECONDS = 2.0
PASS_PERCENTAGE = 95.0

# Design Document Section 4.4.4, Table 3: 30 searches (10 title, 8 employer, 8 skill, 4 deadline)
TEST_SEARCHES = [
    *[("title", term, {"q": term, "sort": "relevance"}) for term in (
        "software", "data analyst", "marketing", "intern", "engineer",
        "design", "research", "finance", "support", "python",
    )],
    *[("employer", term, {"employer": term}) for term in (
        "Vodafone", "Orange", "Zewail", "Microsoft",
        "Bank", "Tech", "Labs", "Consulting",
    )],
    *[("skill", term, {"skill": term}) for term in (
        "python", "sql", "excel", "communication",
        "java", "figma", "flask", "machine learning",
    )],
    *[("deadline", term, {"deadline": term, "sort": "deadline"}) for term in (
        "2026-12-31", "2027-01-31", "2027-03-01", "2027-06-30",
    )],
]

EXPLAIN_CASES = [
    ("title_search", {"q": "software", "sort": "relevance"}),
    ("employer_search", {"employer": "Vodafone"}),
    ("skill_search", {"skill": "python"}),
    ("deadline_search", {"deadline": "2027-01-31", "sort": "deadline"}),
]


def _percentile(sorted_values, pct):
    if not sorted_values:
        return 0.0
    rank = max(0, min(len(sorted_values) - 1, math.ceil((pct / 100.0) * len(sorted_values)) - 1))
    return sorted_values[rank]


def compute_stats(results, threshold_sec=THRESHOLD_SECONDS):
    """Compute summary metrics and NFR-01 pass status from measured search rows."""
    if not results:
        raise ValueError("Cannot compute stats for empty results.")

    times = [r["elapsed_sec"] for r in results]
    ordered = sorted(times)
    total = len(results)
    ok_under = sum(
        1 for r in results
        if r["status_code"] == 200 and r["elapsed_sec"] <= threshold_sec
    )
    pct_under = (100.0 * ok_under) / total
    all_http_200 = all(r["status_code"] == 200 for r in results)

    return {
        "total": total,
        "under_threshold": ok_under,
        "pct_under_threshold": round(pct_under, 2),
        "all_http_200": all_http_200,
        "passed": pct_under >= PASS_PERCENTAGE and all_http_200,
        "min_sec": round(ordered[0], 6),
        "mean_sec": round(statistics.mean(times), 6),
        "median_sec": round(statistics.median(times), 6),
        "p95_sec": round(_percentile(ordered, 95), 6),
        "max_sec": round(ordered[-1], 6),
    }


def _run_http_search(base_url, params):
    query = urllib.parse.urlencode(params)
    url = f"{base_url.rstrip('/')}/opportunities?{query}"
    req = urllib.request.Request(
        url,
        headers={"Cache-Control": "no-cache", "Pragma": "no-cache"},
    )
    start = time.perf_counter()
    with urllib.request.urlopen(req, timeout=15) as resp:
        resp.read()
        status = resp.status
    elapsed = time.perf_counter() - start
    return status, elapsed


def _run_client_search(client, params):
    start = time.perf_counter()
    resp = client.get("/opportunities", query_string=params)
    _ = resp.data
    elapsed = time.perf_counter() - start
    return resp.status_code, elapsed


def run_benchmark_pass(mode, base_url=None, client=None):
    rows = []
    for idx, (category, term, params) in enumerate(TEST_SEARCHES, start=1):
        if mode == "http":
            status, elapsed = _run_http_search(base_url, params)
        else:
            status, elapsed = _run_client_search(client, params)

        rows.append({
            "index": idx,
            "category": category,
            "term": term,
            "params": params,
            "status_code": status,
            "elapsed_sec": round(elapsed, 6),
            "within_threshold": status == 200 and elapsed <= THRESHOLD_SECONDS,
        })
    return rows


def collect_explain_and_counts():
    """Connect to live MySQL, verify dataset counts, and collect EXPLAIN rows."""
    conn = pymysql.connect(
        host=Config.DB_HOST,
        port=Config.DB_PORT,
        user=Config.DB_USER,
        password=Config.DB_PASSWORD,
        database=Config.DB_NAME,
        cursorclass=pymysql.cursors.DictCursor,
    )
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT COUNT(*) AS published_count FROM opportunities "
                "WHERE status = 'published' AND deadline >= CURDATE()"
            )
            published_count = cur.fetchone()["published_count"]

            cur.execute("SELECT COUNT(*) AS employer_count FROM employer_profiles")
            employer_count = cur.fetchone()["employer_count"]

            explain_outputs = {}
            for name, kwargs in EXPLAIN_CASES:
                sql, params = Opportunity.build_search_query(**kwargs)
                cur.execute(f"EXPLAIN {sql}", params)
                explain_outputs[name] = {
                    "sql": sql,
                    "params": params,
                    "rows": cur.fetchall(),
                }
        return {
            "published_open_opportunities": published_count,
            "employer_profiles": employer_count,
            "explain": explain_outputs,
        }
    finally:
        conn.close()


def _format_explain_text(explain_bundle):
    lines = [
        f"Published open opportunities in DB: {explain_bundle['published_open_opportunities']}",
        f"Employer profiles in DB: {explain_bundle['employer_profiles']}",
        "",
    ]
    for name, entry in explain_bundle["explain"].items():
        lines.append(f"=== {name} ===")
        lines.append(f"SQL: {entry['sql']}")
        lines.append(f"Params: {entry['params']}")
        for row in entry["rows"]:
            lines.append(
                "  "
                + " | ".join(
                    f"{k}={row.get(k)}"
                    for k in ("id", "select_type", "table", "type", "possible_keys", "key", "key_len", "rows", "Extra")
                )
            )
        lines.append("")
    return "\n".join(lines)


def _format_markdown_report(payload):
    cold_stats = payload["cold_stats"]
    warm_stats = payload["warm_stats"]
    lines = [
        "# NFR-01 Search Performance Test Evidence",
        "",
        f"- **Timestamp (UTC):** {payload['timestamp_utc']}",
        f"- **Mode:** `{payload['mode']}`",
        f"- **Dataset:** {payload['db_counts']['published_open_opportunities']} open published opportunities across {payload['db_counts']['employer_profiles']} employers",
        f"- **Pass Criterion:** ≥ {PASS_PERCENTAGE:.0f}% of 30 requests return HTTP 200 within {THRESHOLD_SECONDS:.1f}s",
        "",
        "## Summary",
        "",
        "| Run | Passed (< 2.0s) | % Under 2.0s | Min (s) | Mean (s) | Median (s) | P95 (s) | Max (s) | Result |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---|",
        (
            f"| Cold | {cold_stats['under_threshold']}/{cold_stats['total']} | "
            f"{cold_stats['pct_under_threshold']}% | {cold_stats['min_sec']:.4f} | "
            f"{cold_stats['mean_sec']:.4f} | {cold_stats['median_sec']:.4f} | "
            f"{cold_stats['p95_sec']:.4f} | {cold_stats['max_sec']:.4f} | "
            f"{'PASS' if cold_stats['passed'] else 'FAIL'} |"
        ),
        (
            f"| Warm | {warm_stats['under_threshold']}/{warm_stats['total']} | "
            f"{warm_stats['pct_under_threshold']}% | {warm_stats['min_sec']:.4f} | "
            f"{warm_stats['mean_sec']:.4f} | {warm_stats['median_sec']:.4f} | "
            f"{warm_stats['p95_sec']:.4f} | {warm_stats['max_sec']:.4f} | "
            f"{'PASS' if warm_stats['passed'] else 'FAIL'} |"
        ),
        "",
        "## Individual Search Measurements (30 Requests)",
        "",
        "| # | Category | Term | Cold Status | Cold Time (s) | Warm Status | Warm Time (s) | Result |",
        "|---:|---|---|---:|---:|---:|---:|---|",
    ]
    for c_row, w_row in zip(payload["cold_results"], payload["warm_results"]):
        status_txt = "PASS" if (c_row["within_threshold"] and w_row["within_threshold"]) else "FAIL"
        lines.append(
            f"| {c_row['index']} | {c_row['category']} | `{c_row['term']}` | "
            f"{c_row['status_code']} | {c_row['elapsed_sec']:.4f} | "
            f"{w_row['status_code']} | {w_row['elapsed_sec']:.4f} | {status_txt} |"
        )
    lines.append("")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="Run NFR-01 30-search performance test and EXPLAIN.")
    parser.add_argument("--mode", choices=("http", "test-client"), default="http")
    parser.add_argument("--base-url", default="http://127.0.0.1:5000")
    parser.add_argument(
        "--out-dir",
        default=os.path.join(PROJECT_ROOT, "docs", "testing-evidence"),
    )
    args = parser.parse_args()

    try:
        explain_bundle = collect_explain_and_counts()
    except Exception as exc:
        print(f"ERROR: Could not connect to MySQL to collect EXPLAIN/counts: {exc}", file=sys.stderr)
        return 1

    client = None
    if args.mode == "test-client":
        app = create_app()
        client = app.test_client()

    try:
        cold_results = run_benchmark_pass(args.mode, base_url=args.base_url, client=client)
        warm_results = run_benchmark_pass(args.mode, base_url=args.base_url, client=client)
    except urllib.error.URLError as exc:
        print(f"ERROR: Could not reach Flask server at {args.base_url}: {exc}", file=sys.stderr)
        return 1
    except Exception as exc:
        print(f"ERROR: Search execution failed: {exc}", file=sys.stderr)
        return 1

    cold_stats = compute_stats(cold_results)
    warm_stats = compute_stats(warm_results)

    os.makedirs(args.out_dir, exist_ok=True)
    payload = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "mode": args.mode,
        "db_counts": {
            "published_open_opportunities": explain_bundle["published_open_opportunities"],
            "employer_profiles": explain_bundle["employer_profiles"],
        },
        "cold_stats": cold_stats,
        "warm_stats": warm_stats,
        "cold_results": cold_results,
        "warm_results": warm_results,
    }

    md_path = os.path.join(args.out_dir, "nfr01_search_perf_results.md")
    json_path = os.path.join(args.out_dir, "nfr01_search_perf_results.json")
    explain_path = os.path.join(args.out_dir, "nfr01_explain_output.txt")

    with open(md_path, "w", encoding="utf-8") as fh:
        fh.write(_format_markdown_report(payload))
    with open(json_path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2, default=str)
    with open(explain_path, "w", encoding="utf-8") as fh:
        fh.write(_format_explain_text(explain_bundle))

    print(
        f"Cold: {cold_stats['under_threshold']}/30 ({cold_stats['pct_under_threshold']}%) <= 2.0s, "
        f"p95={cold_stats['p95_sec']:.4f}s | "
        f"Warm: {warm_stats['under_threshold']}/30 ({warm_stats['pct_under_threshold']}%) <= 2.0s, "
        f"p95={warm_stats['p95_sec']:.4f}s"
    )
    print(f"Evidence written to: {args.out_dir}")
    return 0 if cold_stats["passed"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
