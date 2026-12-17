"""Reproducible performance-test seed generator for NFR-01.

Generates at least 100 approved employers and 1,000 published opportunities
matching the 30 search terms in Design Document Table 3 without duplicating
existing records or altering existing demo seed data.
"""

import argparse
from datetime import date, datetime, timedelta
import os
import sys

import pymysql
from werkzeug.security import generate_password_hash

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SRC_DIR = os.path.join(PROJECT_ROOT, "src")
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

from app.config import Config  # noqa: E402

EMPLOYER_PREFIXES = (
    "Vodafone",
    "Orange",
    "Zewail",
    "Microsoft",
    "Bank",
    "Tech",
    "Labs",
    "Consulting",
)

TITLE_TEMPLATES = (
    "Software Engineering Intern",
    "Data Analyst Intern",
    "Marketing Operations Intern",
    "Backend Developer Intern",
    "Systems Engineer Trainee",
    "Product Design Intern",
    "Applied Research Intern",
    "Finance & Analytics Intern",
    "Cloud Support Associate",
    "Python Automation Intern",
)

SKILL_SETS = (
    "python, sql, flask",
    "sql, excel, communication",
    "communication, excel, analytics",
    "java, sql, git",
    "figma, design, communication",
    "python, machine learning, sql",
    "flask, python, rest api",
    "excel, finance, communication",
    "linux, networking, sql",
    "python, data analysis, machine learning",
)

OPP_TYPES = ("internship", "training", "part_time", "full_time", "other")
REMOTE_OPTIONS = ("on_site", "remote", "hybrid")
LOCATIONS = ("Cairo, Egypt", "Giza, Egypt", "Alexandria, Egypt", "Smart Village", None)
DEADLINE_CANDIDATES = (
    date(2026, 12, 31),
    date(2027, 1, 31),
    date(2027, 3, 1),
    date(2027, 6, 30),
)


def _future_deadlines(today=None):
    ref = today or date.today()
    out = []
    for idx, d in enumerate(DEADLINE_CANDIDATES):
        out.append(d if d >= ref else ref + timedelta(days=14 * (idx + 1)))
    return out


def generate_seed_plan(num_employers=100, opps_per_employer=10, today=None):
    """Build deterministic employer and opportunity records for NFR-01 seeding."""
    deadlines = _future_deadlines(today=today)
    employers = []
    opportunities = []

    for emp_idx in range(1, num_employers + 1):
        prefix = EMPLOYER_PREFIXES[(emp_idx - 1) % len(EMPLOYER_PREFIXES)]
        org_name = f"{prefix} Group {emp_idx:03d}"
        email = f"perf_emp_{emp_idx:03d}@icp-perf.test"
        employers.append({
            "index": emp_idx,
            "full_name": f"{prefix} Recruiter {emp_idx:03d}",
            "email": email,
            "organization_name": org_name,
            "industry": "Technology" if emp_idx % 2 else "Finance & Consulting",
            "location": LOCATIONS[(emp_idx - 1) % 4],
        })

        for opp_idx in range(1, opps_per_employer + 1):
            base_title = TITLE_TEMPLATES[(opp_idx - 1) % len(TITLE_TEMPLATES)]
            title = f"{base_title} ({prefix} #{emp_idx:03d}-{opp_idx:02d})"
            remote_status = REMOTE_OPTIONS[(emp_idx + opp_idx) % len(REMOTE_OPTIONS)]
            location = None if remote_status == "remote" else LOCATIONS[(emp_idx + opp_idx) % 4]
            opportunities.append({
                "employer_email": email,
                "title": title,
                "description": (
                    f"Join {org_name} as a {base_title} working on production projects "
                    "with university mentors and engineering teams."
                ),
                "type": OPP_TYPES[(emp_idx + opp_idx) % len(OPP_TYPES)],
                "location": location,
                "remote_status": remote_status,
                "eligibility": "Undergraduate or recent graduate students.",
                "required_skills": SKILL_SETS[(opp_idx - 1) % len(SKILL_SETS)],
                "application_instructions": "Submit your CV through the ICP portal.",
                "deadline": deadlines[(emp_idx + opp_idx) % len(deadlines)],
            })

    return employers, opportunities


def seed_performance_data(num_employers=100, opps_per_employer=10):
    """Insert performance test employers and opportunities idempotently into MySQL."""
    employers, opportunities = generate_seed_plan(
        num_employers=num_employers,
        opps_per_employer=opps_per_employer,
    )
    password_hash = generate_password_hash("PerfSeedPass123!")

    conn = pymysql.connect(
        host=Config.DB_HOST,
        port=Config.DB_PORT,
        user=Config.DB_USER,
        password=Config.DB_PASSWORD,
        database=Config.DB_NAME,
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=False,
    )
    inserted_employers = 0
    inserted_opportunities = 0
    now = datetime.now()

    try:
        with conn.cursor() as cur:
            cur.executemany(
                "INSERT IGNORE INTO users (full_name, email, password_hash, role, account_status) "
                "VALUES (%s, %s, %s, 'employer', 'active')",
                [(e["full_name"], e["email"], password_hash) for e in employers],
            )

            email_list = [e["email"] for e in employers]
            placeholders = ", ".join(["%s"] * len(email_list))
            cur.execute(
                f"SELECT user_id, email FROM users WHERE email IN ({placeholders})",
                email_list,
            )
            user_id_by_email = {row["email"]: row["user_id"] for row in cur.fetchall()}

            for e in employers:
                uid = user_id_by_email[e["email"]]
                cur.execute(
                    "INSERT IGNORE INTO employer_profiles "
                    "(user_id, organization_name, description, industry, location, "
                    "contact_email, verification_status) "
                    "VALUES (%s, %s, %s, %s, %s, %s, 'approved')",
                    (
                        uid,
                        e["organization_name"],
                        f"Performance seed employer profile for {e['organization_name']}.",
                        e["industry"],
                        e["location"],
                        e["email"],
                    ),
                )
                inserted_employers += cur.rowcount

            user_ids = list(user_id_by_email.values())
            uid_placeholders = ", ".join(["%s"] * len(user_ids))
            cur.execute(
                f"SELECT employer_profile_id, user_id FROM employer_profiles "
                f"WHERE user_id IN ({uid_placeholders})",
                user_ids,
            )
            ep_by_uid = {row["user_id"]: row["employer_profile_id"] for row in cur.fetchall()}
            ep_by_email = {
                email: ep_by_uid[uid] for email, uid in user_id_by_email.items()
            }

            ep_ids = list(ep_by_email.values())
            ep_placeholders = ", ".join(["%s"] * len(ep_ids))
            cur.execute(
                f"SELECT employer_profile_id, title FROM opportunities "
                f"WHERE employer_profile_id IN ({ep_placeholders})",
                ep_ids,
            )
            existing_titles = {
                (row["employer_profile_id"], row["title"]) for row in cur.fetchall()
            }

            to_insert = []
            for opp in opportunities:
                ep_id = ep_by_email[opp["employer_email"]]
                if (ep_id, opp["title"]) in existing_titles:
                    continue
                to_insert.append((
                    ep_id,
                    opp["title"],
                    opp["description"],
                    opp["type"],
                    opp["location"],
                    opp["remote_status"],
                    opp["eligibility"],
                    opp["required_skills"],
                    opp["application_instructions"],
                    opp["deadline"],
                    now,
                ))

            if to_insert:
                cur.executemany(
                    "INSERT INTO opportunities "
                    "(employer_profile_id, title, description, type, location, remote_status, "
                    "eligibility, required_skills, application_instructions, deadline, "
                    "status, published_at) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'published', %s)",
                    to_insert,
                )
                inserted_opportunities = cur.rowcount

        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

    return {
        "employers_planned": len(employers),
        "opportunities_planned": len(opportunities),
        "employers_inserted": inserted_employers,
        "opportunities_inserted": inserted_opportunities,
    }


def main():
    parser = argparse.ArgumentParser(description="Seed 100 employers & 1,000 opportunities for NFR-01.")
    parser.add_argument("--employers", type=int, default=100)
    parser.add_argument("--per-employer", type=int, default=10)
    parser.add_argument("--dry-run", action="store_true", help="Print plan counts without touching MySQL.")
    args = parser.parse_args()

    if args.dry_run:
        employers, opps = generate_seed_plan(args.employers, args.per_employer)
        print(f"Dry run: planned {len(employers)} employers and {len(opps)} opportunities.")
        return

    summary = seed_performance_data(args.employers, args.per_employer)
    print(
        f"Seeded NFR-01 data: {summary['employers_inserted']} new employers "
        f"(of {summary['employers_planned']} planned), "
        f"{summary['opportunities_inserted']} new opportunities "
        f"(of {summary['opportunities_planned']} planned)."
    )


if __name__ == "__main__":
    main()
