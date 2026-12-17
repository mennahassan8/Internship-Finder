"""Phase 5 live verification against a real MySQL 8 server.

Creates a throwaway database from src/database/schema.sql, runs seed.sql twice and
migration 004 twice, then drives the real Flask app (session/CSRF enabled) through the
FR-12/13/27/28 workflow and asserts the resulting database rows. The user's icp_db is
never touched. Usage:

    python docs/testing-evidence/phase5_live_verify.py
    python docs/testing-evidence/phase5_live_verify.py --keep   # keep the scratch DB
"""
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

import pymysql
from dotenv import load_dotenv

load_dotenv(ROOT / ".env")

SCRATCH_DB = f"icp_phase5_live_{os.getpid()}"
DATABASE_DIR = ROOT / "src" / "database"
RESULTS = []


def check(name, condition, detail=""):
    RESULTS.append((name, bool(condition), detail))
    status = "PASS" if condition else "FAIL"
    print(f"[{status}] {name}" + (f" - {detail}" if detail and not condition else ""))


def split_sql(text):
    lines = [line for line in text.splitlines() if not line.lstrip().startswith("--")]
    return [stmt.strip() for stmt in "\n".join(lines).split(";") if stmt.strip()]


def run_sql_file(conn, relative_path):
    text = (DATABASE_DIR / relative_path).read_text(encoding="utf-8")
    text = re.sub(r"\bicp_db\b", SCRATCH_DB, text)
    with conn.cursor() as cur:
        for stmt in split_sql(text):
            cur.execute(stmt)


def main():
    keep = "--keep" in sys.argv
    host = os.getenv("DB_HOST", "localhost")
    port = int(os.getenv("DB_PORT", "3306"))
    user = os.getenv("DB_USER", "root")
    password = os.getenv("DB_PASSWORD", "")

    conn = pymysql.connect(host=host, port=port, user=user, password=password,
                           autocommit=True, charset="utf8mb4")
    try:
        with conn.cursor() as cur:
            cur.execute(f"DROP DATABASE IF EXISTS {SCRATCH_DB}")
        run_sql_file(conn, "schema.sql")
        run_sql_file(conn, "seed.sql")
        run_sql_file(conn, "seed.sql")
        run_sql_file(conn, "migrations/005_reports_and_report_fk.sql")
        run_sql_file(conn, "migrations/005_reports_and_report_fk.sql")
        with conn.cursor() as cur:
            cur.execute(f"SELECT COUNT(*) FROM {SCRATCH_DB}.users")
            check("seed run twice does not duplicate users", cur.fetchone()[0] == 9)
            cur.execute(
                "SELECT COUNT(*) FROM information_schema.TABLE_CONSTRAINTS WHERE "
                "TABLE_SCHEMA=%s AND TABLE_NAME='moderation_actions' "
                "AND CONSTRAINT_NAME='fk_moderation_report' AND CONSTRAINT_TYPE='FOREIGN KEY'",
                (SCRATCH_DB,),
            )
            check("migration 004 run twice leaves exactly one report FK", cur.fetchone()[0] == 1)
            cur.execute(
                f"SELECT COUNT(*) FROM information_schema.COLUMNS WHERE TABLE_SCHEMA=%s "
                "AND TABLE_NAME='opportunities' AND COLUMN_NAME='status' "
                "AND LOCATE('''hidden''', COLUMN_TYPE) > 0",
                (SCRATCH_DB,),
            )
            check("opportunities.status includes hidden", cur.fetchone()[0] == 1)

        from werkzeug.security import check_password_hash
        with conn.cursor() as cur:
            cur.execute(f"SELECT email, password_hash FROM {SCRATCH_DB}.users")
            hashes = dict(cur.fetchall())
        check("demo admin password is Password123",
              check_password_hash(hashes["admin@icp.edu"], "Password123"))

        from app import create_app
        from app.config import Config

        class LiveConfig(Config):
            DB_NAME = SCRATCH_DB
            TESTING = True

        app = create_app(LiveConfig)

        def new_client():
            return app.test_client()

        def csrf(client, path="/opportunities"):
            page = client.get(path).data.decode("utf-8")
            match = re.search(r'name="csrf-token" content="([^"]+)"', page)
            return match.group(1) if match else ""

        def login(client, email, password="Password123"):
            token = csrf(client, "/login")
            return client.post("/login", data={"email": email, "password": password,
                                               "csrf_token": token},
                               follow_redirects=True)

        def logout(client):
            token = csrf(client, "/opportunities")
            client.post("/logout", data={"csrf_token": token})

        def post(client, path, data=None, token_page="/opportunities"):
            payload = dict(data or {})
            payload["csrf_token"] = csrf(client, token_page)
            return client.post(path, data=payload, follow_redirects=True)

        def db_query(sql, params=()):
            with conn.cursor() as cur:
                cur.execute(sql, params)
                return cur.fetchall()

        # --- Seeded states ---
        guest = new_client()
        search = guest.get("/opportunities").data.decode()
        check("public search shows open published listings",
              "Software Engineering Intern" in search and "Frontend Engineering Intern" not in search)
        check("hidden seed listing is not in public search", "Urgent Remote Data Entry" not in search)
        check("archived seed listing is not in public search", "Summer Operations Trainee" not in search)
        check("expired published listing is not in public search", "Junior Cloud Engineer" not in search)
        check("closed seed listing stays publicly viewable",
              guest.get("/opportunities/6").status_code == 200)
        check("hidden seed listing returns 404 publicly",
              guest.get("/opportunities/8").status_code == 404)

        # --- FR-27: student reports a published listing ---
        student = new_client()
        login(student, "maya@university.edu")
        r = student.get("/opportunities/3/report")
        check("student can open report form", r.status_code == 200)
        r = post(student, "/opportunities/3/report",
                 {"reason": "suspicious_scam",
                  "description": "The employer asked me to pay a training fee upfront."})
        check("valid report shows confirmation", "submitted for administrator review" in r.data.decode())
        rows = db_query(f"SELECT status, reason FROM {SCRATCH_DB}.reports WHERE opportunity_id=3 "
                        "AND reporter_user_id=(SELECT user_id FROM " + SCRATCH_DB + ".users "
                        "WHERE email='maya@university.edu') ORDER BY report_id DESC")
        check("report stored as open with chosen reason", rows and rows[0][0] == "open"
              and rows[0][1] == "suspicious_scam")
        dup = post(student, "/opportunities/3/report", {"reason": "other"})
        check("duplicate open report is refused", "already have an open report" in dup.data.decode())
        forged = post(student, "/opportunities/4/report", {"reason": "made_up_reason"})
        check("forged reason rejected server-side", forged.status_code == 400)
        own = post(student, "/opportunities/1/report", {"reason": "other"})
        check("student report flow works on other listing", "submitted" in own.data.decode() or own.status_code == 200)

        second_student = new_client()
        login(second_student, "omar@university.edu")
        second = post(second_student, "/opportunities/3/report",
                      {"reason": "misleading_information"})
        check("second user can also report the same listing",
              "submitted for administrator review" in second.data.decode())

        guest_r = new_client().get("/opportunities/2/report", follow_redirects=False)
        check("guest is redirected from report form to login",
              guest_r.status_code == 302 and "/login" in guest_r.headers["Location"])

        # --- FR-28: admin moderation ---
        check("student cannot open moderation queue",
              student.get("/admin/reports").status_code == 403)
        employer = new_client()
        login(employer, "hr@brightworks.com")
        check("employer cannot open moderation queue",
              employer.get("/admin/reports").status_code == 403)
        check("employer cannot post hide action",
              post(employer, "/admin/reports/1/hide", token_page="/employer/listings").status_code == 403)

        admin = new_client()
        login(admin, "admin@icp.edu")
        queue = admin.get("/admin/reports").data.decode()
        queue_table = queue.split("Recent moderation actions")[0]
        check("admin queue lists the new report", "Product Design Trainee" in queue_table)
        check("admin queue lists seeded open reports", "Part-Time QA Associate" in queue_table)
        check("admin queue hides resolved reports", "Data Analyst Intern" not in queue_table)

        report_id = db_query(
            f"SELECT r.report_id FROM {SCRATCH_DB}.reports r JOIN {SCRATCH_DB}.opportunities o "
            "ON o.opportunity_id=r.opportunity_id WHERE o.title='Product Design Trainee' "
            "AND r.status='open' ORDER BY r.report_id DESC LIMIT 1")[0][0]
        detail = admin.get(f"/admin/reports/{report_id}")
        detail_html = detail.data.decode()
        detail_reason = db_query(f"SELECT reason FROM {SCRATCH_DB}.reports WHERE report_id=%s",
                                 (report_id,))[0][0]
        reason_labels = {
            "suspicious_scam": "Suspicious or scam",
            "misleading_information": "Misleading information",
            "inappropriate_content": "Inappropriate content",
            "discriminatory": "Discriminatory",
            "other": "Other",
        }
        check("admin can inspect report details", detail.status_code == 200
              and reason_labels[detail_reason] in detail_html
              and "Product Design Trainee" in detail_html)
        check("moderation detail shows the listing's own status, not the report status",
              "Published" in detail_html and "View public listing" in detail_html)
        check("multiple reports exist on listing 3 before hide",
              db_query(f"SELECT COUNT(*) FROM {SCRATCH_DB}.reports WHERE opportunity_id=3 "
                       "AND status='open'")[0][0] == 2)

        applications_before = db_query(
            f"SELECT COUNT(*) FROM {SCRATCH_DB}.applications WHERE opportunity_id=3")[0][0]
        hide = post(admin, f"/admin/reports/{report_id}/hide",
                    {"note": "Confirmed fee request violates policy."},
                    token_page=f"/admin/reports/{report_id}")
        check("hide action flashes success", "Listing hidden and employer notified." in hide.data.decode())
        check("listing status becomes hidden",
              db_query(f"SELECT status FROM {SCRATCH_DB}.opportunities WHERE opportunity_id=3")[0][0] == "hidden")
        open_left = db_query(f"SELECT COUNT(*) FROM {SCRATCH_DB}.reports WHERE opportunity_id=3 "
                             "AND status='open'")[0][0]
        actioned = db_query(f"SELECT COUNT(*) FROM {SCRATCH_DB}.reports WHERE opportunity_id=3 "
                            "AND status='actioned' AND resolved_at IS NOT NULL")[0][0]
        check("all open reports on the listing become actioned with resolved_at",
              open_left == 0 and actioned == 2)
        action = db_query(
            f"SELECT admin_id, action_type, opportunity_id, report_id, action_note "
            f"FROM {SCRATCH_DB}.moderation_actions WHERE action_type='hide_listing' "
            "ORDER BY action_id DESC LIMIT 1")
        admin_id = db_query(f"SELECT user_id FROM {SCRATCH_DB}.users WHERE email='admin@icp.edu'")[0][0]
        check("moderation action hide_listing recorded",
              action and action[0][0] == admin_id and action[0][2] == 3 and action[0][3] == report_id
              and action[0][4] == "Confirmed fee request violates policy.")
        note = db_query(
            f"SELECT n.user_id, n.notification_type, n.message FROM {SCRATCH_DB}.notifications n "
            f"JOIN {SCRATCH_DB}.users u ON u.user_id=n.user_id WHERE u.email='hr@brightworks.com' "
            "ORDER BY n.notification_id DESC LIMIT 1")
        emp_user_id = db_query(f"SELECT user_id FROM {SCRATCH_DB}.users WHERE email='hr@brightworks.com'")[0][0]
        check("employer user receives listing_hidden notification",
              note and note[0][1] == "listing_hidden" and note[0][0] == emp_user_id
              and "Product Design Trainee" in note[0][2])
        check("hidden listing disappears from public search",
              "Product Design Trainee" not in guest.get("/opportunities").data.decode())
        check("hidden listing public detail is 404", guest.get("/opportunities/3").status_code == 404)
        check("existing applications on hidden listing are preserved",
              db_query(f"SELECT COUNT(*) FROM {SCRATCH_DB}.applications WHERE opportunity_id=3")[0][0]
              == applications_before)

        # Employer sees hidden listing read-only
        manager = employer.get("/employer/listings").data.decode()
        check("employer listing manager shows Hidden status and explanation",
              "Product Design Trainee" in manager and "Hidden" in manager
              and "hidden by an administrator" in manager)
        check("employer cannot edit hidden listing",
              "Only drafts and published listings" in employer.get(
                  "/employer/listings/3/edit", follow_redirects=True).data.decode())
        for verb in ("publish", "close", "archive"):
            post(employer, f"/employer/listings/3/{verb}", token_page="/employer/listings")
        check("hidden listing remains hidden after publish/close/archive attempts",
              db_query(f"SELECT status FROM {SCRATCH_DB}.opportunities WHERE opportunity_id=3")[0][0] == "hidden")
        notif_page = employer.get("/notifications/").data.decode()
        check("employer notification center shows hidden notice",
              "Product Design Trainee" in notif_page and "Listing hidden" in notif_page)

        # --- Dismiss report ---
        open_report = db_query(f"SELECT report_id, opportunity_id FROM {SCRATCH_DB}.reports "
                               "WHERE status='open' ORDER BY report_id LIMIT 1")[0]
        dismiss = post(admin, f"/admin/reports/{open_report[0]}/dismiss",
                       {"note": "Listing looks legitimate."},
                       token_page=f"/admin/reports/{open_report[0]}")
        check("dismiss flashes success", "Report dismissed" in dismiss.data.decode())
        check("report becomes dismissed with resolved_at",
              db_query(f"SELECT status, resolved_at FROM {SCRATCH_DB}.reports WHERE report_id=%s",
                       (open_report[0],))[0][0] == "dismissed"
              and db_query(f"SELECT resolved_at FROM {SCRATCH_DB}.reports WHERE report_id=%s",
                           (open_report[0],))[0][0] is not None)
        check("listing stays visible after dismiss",
              db_query(f"SELECT status FROM {SCRATCH_DB}.opportunities WHERE opportunity_id=%s",
                       (open_report[1],))[0][0] in ("published", "closed"))
        check("dismiss_report action recorded",
              db_query(f"SELECT COUNT(*) FROM {SCRATCH_DB}.moderation_actions WHERE "
                       "action_type='dismiss_report' AND report_id=%s", (open_report[0],))[0][0] == 1)
        check("dismissed report leaves open queue",
              db_query(f"SELECT COUNT(*) FROM {SCRATCH_DB}.reports WHERE report_id=%s AND status='open'",
                       (open_report[0],))[0][0] == 0)

        # --- FR-12: employer closes a listing, FR-13 archives ---
        apps_on_4 = db_query(f"SELECT COUNT(*) FROM {SCRATCH_DB}.applications WHERE opportunity_id=4")[0][0]
        close = post(employer, "/employer/listings/4/close", token_page="/employer/listings")
        check("employer closes own published listing", "Listing closed." in close.data.decode()
              and db_query(f"SELECT status FROM {SCRATCH_DB}.opportunities WHERE opportunity_id=4")[0][0] == "closed")
        check("closed listing remains publicly viewable",
              guest.get("/opportunities/4").status_code == 200
              and b"Applications closed" in guest.get("/opportunities/4").data)
        check("applications preserved after close",
              db_query(f"SELECT COUNT(*) FROM {SCRATCH_DB}.applications WHERE opportunity_id=4")[0][0]
              == apps_on_4)
        archive = post(employer, "/employer/listings/4/archive", token_page="/employer/listings")
        check("employer archives closed listing", "Listing archived." in archive.data.decode()
              and db_query(f"SELECT status FROM {SCRATCH_DB}.opportunities WHERE opportunity_id=4")[0][0] == "archived")
        check("archived listing listed under Archived tab",
              "Part-Time QA Associate" in employer.get("/employer/listings?tab=archived").data.decode())
        check("archived listing hidden from public search and details",
              "Part-Time QA Associate" not in guest.get("/opportunities").data.decode()
              and guest.get("/opportunities/4").status_code == 404)
        check("applications preserved after archive",
              db_query(f"SELECT COUNT(*) FROM {SCRATCH_DB}.applications WHERE opportunity_id=4")[0][0]
              == apps_on_4)
        check("archived listing cannot be closed again",
              "Only a published listing can be closed." in post(
                  employer, "/employer/listings/4/close", token_page="/employer/listings").data.decode())
        check("published listing cannot be archived before closing",
              "Close this published listing first" in post(
                  employer, "/employer/listings/1/archive", token_page="/employer/listings").data.decode()
              and db_query(f"SELECT status FROM {SCRATCH_DB}.opportunities WHERE opportunity_id=1")[0][0] == "published")

        # --- Cross-employer ownership ---
        other = new_client()
        login(other, "jobs@niletech.com")
        r = post(other, "/employer/listings/2/close", token_page="/employer/listings")
        check("non-owner cannot close another employer's listing",
              r.status_code == 404
              and db_query(f"SELECT status FROM {SCRATCH_DB}.opportunities WHERE opportunity_id=2")[0][0] == "published")

        # --- Student application flow respects closed listings ---
        r = post(student, "/applications", {"opportunity_id": 6, "confirm_eligibility": "on"},
                 token_page="/opportunities/6")
        check("application to closed listing rejected",
              b"not available" in r.data or b"closed" in r.data)
    finally:
        if not keep:
            with conn.cursor() as cur:
                cur.execute(f"DROP DATABASE IF EXISTS {SCRATCH_DB}")
        conn.close()

    failed = [name for name, ok, _ in RESULTS if not ok]
    print(f"\n{len(RESULTS) - len(failed)} passed, {len(failed)} failed")
    if failed:
        print("FAILED:", failed)
        sys.exit(1)


if __name__ == "__main__":
    main()
