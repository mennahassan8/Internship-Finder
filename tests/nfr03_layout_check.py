"""NFR-03 responsive layout check for ICP (Playwright + Chromium).

Starts a throwaway MySQL database (schema.sql + seed.sql, never touches icp_db),
boots the real Flask app against it, signs in as student/employer/admin and checks
the nine required pages at 360x740 and 1280x800 for horizontal overflow
(document.documentElement.scrollWidth <= window.innerWidth). Screenshots and a
pass/fail report are written under docs/testing-evidence/nfr03/.

Run from the project root:
    python tests/nfr03_layout_check.py
Requires: a reachable MySQL 8 server (same DB_* env/.env as the app), Playwright and
its Chromium browser (python -m playwright install chromium).
"""
import json
import os
import re
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pymysql
from dotenv import load_dotenv

load_dotenv(ROOT / ".env")

EVIDENCE_DIR = ROOT / "docs" / "testing-evidence" / "nfr03"
SHOT_DIR = EVIDENCE_DIR / "screenshots"
VIEWPORTS = [(360, 740), (1280, 800)]
ACCOUNTS = {
    "student": "maya@university.edu",
    "employer": "hr@brightworks.com",
    "admin": "admin@icp.edu",
}
PASSWORD = "Password123"
PAGES = [
    ("student", "01-search-explore", "/opportunities"),
    ("student", "02-opportunity-details", "/opportunities/1"),
    ("student", "03-application-submission", "/student/applications/apply/1"),
    ("employer", "04-organization-profile", "/employer/profile"),
    ("employer", "05-listing-editor", "/employer/listings/1/edit"),
    ("employer", "06-employer-listing-manager", "/employer/listings"),
    ("student", "07-report-form", "/opportunities/2/report"),
    ("admin", "08-moderation-queue", "/admin/reports"),
    ("admin", "09-moderation-detail", "/admin/reports/1"),
]

MEASURE_JS = r"""
() => {
  const vw = window.innerWidth;
  const doc = document.documentElement;
  const scrollWidth = doc.scrollWidth;
  const bodyScrollWidth = document.body ? document.body.scrollWidth : scrollWidth;
  const offenders = [];
  for (const el of document.querySelectorAll('body *')) {
    const style = getComputedStyle(el);
    if (style.display === 'none' || style.visibility === 'hidden') continue;
    const r = el.getBoundingClientRect();
    if (r.width === 0 && r.height === 0) continue;
    if (r.right > vw + 1 || r.left < -1) {
      let clipped = false;
      let p = el.parentElement;
      while (p && p !== document.body) {
        const ps = getComputedStyle(p);
        if (/(auto|scroll|hidden)/.test(ps.overflowX)) { clipped = true; break; }
        p = p.parentElement;
      }
      if (!clipped) {
        offenders.push({
          tag: el.tagName.toLowerCase(),
          cls: (el.className || '').toString().slice(0, 60),
          id: el.id || '',
          left: Math.round(r.left),
          right: Math.round(r.right),
          width: Math.round(r.width),
        });
      }
    }
  }
  offenders.sort((a, b) => b.right - a.right);
  const selector = 'button, a.btn, .btn, select, textarea, ' +
    'input:not([type=hidden]):not([type=checkbox]):not([type=radio]), ' +
    '.tab-link, .menu-btn, .skill-chip-remove';
  const smallTargets = [];
  for (const el of document.querySelectorAll(selector)) {
    const style = getComputedStyle(el);
    if (style.display === 'none' || style.visibility === 'hidden') continue;
    const r = el.getBoundingClientRect();
    if (r.width === 0 && r.height === 0) continue;
    if (r.height < 40 || r.width < 40) {
      smallTargets.push({
        tag: el.tagName.toLowerCase(),
        cls: (el.className || '').toString().slice(0, 50),
        text: (el.innerText || el.value || el.getAttribute('aria-label') || '').trim().slice(0, 32),
        w: Math.round(r.width),
        h: Math.round(r.height),
      });
    }
  }
  const meta = document.querySelector('meta[name="viewport"]');
  return {
    innerWidth: vw,
    scrollWidth,
    bodyScrollWidth,
    overflow: scrollWidth > vw,
    overflowCount: offenders.length,
    offenders: offenders.slice(0, 12),
    smallTargets: smallTargets.slice(0, 15),
    smallTargetCount: smallTargets.length,
    viewportMeta: meta ? meta.getAttribute('content') : null,
    title: document.title,
  };
}
"""


def _split_sql(text):
    lines = [line for line in text.splitlines() if not line.lstrip().startswith("--")]
    return [stmt.strip() for stmt in "\n".join(lines).split(";") if stmt.strip()]


def _run_sql_file(conn, db_name, relative_path):
    text = (ROOT / "src" / "database" / relative_path).read_text(encoding="utf-8")
    text = re.sub(r"\bicp_db\b", db_name, text)
    with conn.cursor() as cur:
        for stmt in _split_sql(text):
            cur.execute(stmt)


def _free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _wait_for_server(base_url, timeout=40):
    deadline = time.time() + timeout
    last_error = None
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(base_url + "/login", timeout=2) as resp:
                if resp.status == 200:
                    return
        except Exception as exc:  # noqa: BLE001 - polling until ready
            last_error = exc
            time.sleep(0.4)
    raise RuntimeError(f"Flask server did not start: {last_error}")


def main():
    from playwright.sync_api import sync_playwright

    host = os.getenv("DB_HOST", "localhost")
    port = int(os.getenv("DB_PORT", "3306"))
    user = os.getenv("DB_USER", "root")
    password = os.getenv("DB_PASSWORD", "")
    db_name = f"icp_nfr03_{os.getpid()}"

    conn = pymysql.connect(host=host, port=port, user=user, password=password,
                           autocommit=True, charset="utf8mb4")
    server = None
    results = []
    extras = []
    try:
        with conn.cursor() as cur:
            cur.execute(f"DROP DATABASE IF EXISTS {db_name}")
        _run_sql_file(conn, db_name, "schema.sql")
        _run_sql_file(conn, db_name, "seed.sql")

        app_port = _free_port()
        base_url = f"http://127.0.0.1:{app_port}"
        env = os.environ.copy()
        env.update({
            "DB_NAME": db_name,
            "DB_HOST": host,
            "DB_PORT": str(port),
            "DB_USER": user,
            "DB_PASSWORD": password,
            "PYTHONPATH": str(ROOT / "src"),
            "PYTHONUNBUFFERED": "1",
        })
        server = subprocess.Popen(
            [sys.executable, "-c",
             "from app import create_app; app = create_app(); "
             f"app.run(host='127.0.0.1', port={app_port}, debug=False, use_reloader=False)"],
            cwd=str(ROOT / "src"), env=env,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        _wait_for_server(base_url)

        SHOT_DIR.mkdir(parents=True, exist_ok=True)
        with sync_playwright() as pw:
            browser = pw.chromium.launch()

            def new_page(width, height):
                ctx = browser.new_context(viewport={"width": width, "height": height})
                ctx.route("**/*", lambda route: route.abort()
                          if ("fonts.googleapis.com" in route.request.url
                              or "fonts.gstatic.com" in route.request.url)
                          else route.continue_())
                return ctx, ctx.new_page()

            def login(page, email):
                page.goto(base_url + "/login", wait_until="domcontentloaded")
                page.fill("#email", email)
                page.fill("#password", PASSWORD)
                with page.expect_navigation(wait_until="domcontentloaded"):
                    page.click("button[type=submit]")
                if "/login" in page.url:
                    raise RuntimeError(f"Login failed for {email}")

            for width, height in VIEWPORTS:
                vp_key = f"{width}x{height}"
                (SHOT_DIR / vp_key).mkdir(parents=True, exist_ok=True)
                sessions = {}
                for role, email in ACCOUNTS.items():
                    ctx, page = new_page(width, height)
                    login(page, email)
                    sessions[role] = (ctx, page)

                for role, slug, path in PAGES:
                    ctx, page = sessions[role]
                    resp = page.goto(base_url + path, wait_until="domcontentloaded")
                    page.wait_for_timeout(250)
                    metrics = page.evaluate(MEASURE_JS)
                    shot = SHOT_DIR / vp_key / f"{slug}.png"
                    page.screenshot(path=str(shot), full_page=True)
                    ok = (resp.status == 200 and not metrics["overflow"])
                    results.append({
                        "viewport": vp_key,
                        "page": slug,
                        "role": role,
                        "path": path,
                        "status": resp.status,
                        "pass": ok,
                        "scrollWidth": metrics["scrollWidth"],
                        "innerWidth": metrics["innerWidth"],
                        "bodyScrollWidth": metrics["bodyScrollWidth"],
                        "overflow": metrics["overflow"],
                        "offenders": metrics["offenders"],
                        "smallTargetCount": metrics["smallTargetCount"],
                        "smallTargets": metrics["smallTargets"],
                        "viewportMeta": metrics["viewportMeta"],
                        "screenshot": str(shot.relative_to(ROOT)).replace("\\", "/"),
                    })
                    print(f"[{'PASS' if ok else 'FAIL'}] {vp_key} {slug} "
                          f"status={resp.status} scrollWidth={metrics['scrollWidth']} "
                          f"innerWidth={metrics['innerWidth']} smallTargets={metrics['smallTargetCount']}")

                # Mobile-only interaction checks at 360px
                if width == 360:
                    ctx, page = sessions["student"]
                    page.goto(base_url + "/opportunities", wait_until="domcontentloaded")
                    page.click("#menu-btn")
                    page.wait_for_timeout(120)
                    nav_open = page.evaluate(
                        "() => ({expanded: document.getElementById('menu-btn').getAttribute('aria-expanded'),"
                        " visible: getComputedStyle(document.getElementById('nav')).display !== 'none'})")
                    nav_metrics = page.evaluate(MEASURE_JS)
                    page.screenshot(path=str(SHOT_DIR / vp_key / "10-mobile-nav-open.png"), full_page=True)
                    page.click("#menu-btn")
                    nav_closed = page.evaluate(
                        "() => getComputedStyle(document.getElementById('nav')).display === 'none'")
                    extras.append({
                        "check": "mobile navigation menu opens and closes",
                        "viewport": vp_key,
                        "pass": nav_open["expanded"] == "true" and nav_open["visible"] and nav_closed
                        and not nav_metrics["overflow"],
                        "detail": {"open": nav_open, "closed_hidden": nav_closed,
                                   "overflow": nav_metrics["overflow"],
                                   "offenders": nav_metrics["offenders"][:5]},
                    })

                    ctx, page = sessions["student"]
                    page.goto(base_url + "/opportunities/2/report", wait_until="domcontentloaded")
                    with page.expect_navigation(wait_until="domcontentloaded"):
                        page.click('form[action*="/report"] button[type="submit"]')
                    page.wait_for_timeout(200)
                    err_metrics = page.evaluate(MEASURE_JS)
                    error_count = page.locator(".field-error").count()
                    page.screenshot(path=str(SHOT_DIR / vp_key / "11-report-form-validation-errors.png"),
                                    full_page=True)
                    extras.append({
                        "check": "report form validation errors render without overflow at 360px",
                        "viewport": vp_key,
                        "pass": error_count > 0 and not err_metrics["overflow"],
                        "detail": {"field_errors": error_count,
                                   "overflow": err_metrics["overflow"],
                                   "offenders": err_metrics["offenders"][:5]},
                    })

                    ctx, page = sessions["employer"]
                    page.goto(base_url + "/employer/listings/1/edit", wait_until="domcontentloaded")
                    page.wait_for_timeout(150)
                    before_value = page.input_value("#required_skills")
                    first_option = page.locator(".skill-option").first
                    first_option.scroll_into_view_if_needed()
                    box = first_option.bounding_box()
                    page.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
                    page.fill("#custom_skill", "Django REST")
                    page.click("[data-add-skill]")
                    page.wait_for_timeout(120)
                    after_value = page.input_value("#required_skills")
                    chips = page.locator(".skill-chip").count()
                    picker_metrics = page.evaluate(MEASURE_JS)
                    page.screenshot(path=str(SHOT_DIR / vp_key / "12-skills-picker-interaction.png"),
                                    full_page=True)
                    extras.append({
                        "check": "skills picker works on mobile (tap a skill + add custom skill)",
                        "viewport": vp_key,
                        "pass": chips >= 2 and "Django REST" in after_value and not picker_metrics["overflow"],
                        "detail": {"before": before_value, "after": after_value, "chips": chips,
                                   "overflow": picker_metrics["overflow"],
                                   "offenders": picker_metrics["offenders"][:5]},
                    })

                for ctx, _ in sessions.values():
                    ctx.close()
            browser.close()

        # Report
        total = len(results)
        passed = sum(1 for r in results if r["pass"])
        extras_passed = sum(1 for e in extras if e["pass"])
        report = {
            "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "base_url": base_url,
            "scratch_db": db_name,
            "criteria": "HTTP 200 and document.documentElement.scrollWidth <= window.innerWidth",
            "summary": {
                "pages_checked": total,
                "pages_passed": passed,
                "pages_failed": total - passed,
                "interaction_checks": len(extras),
                "interaction_checks_passed": extras_passed,
            },
            "results": results,
            "extras": extras,
        }
        (EVIDENCE_DIR / "layout-results.json").write_text(
            json.dumps(report, indent=2), encoding="utf-8")

        lines = [
            "# NFR-03 automated responsive layout check — results",
            "",
            f"- Run at: {report['generated_at']}",
            "- Tool: Playwright + headless Chromium; real Flask app against a throwaway MySQL 8 "
            "database created from `schema.sql` + `seed.sql`",
            "- Criterion per page/viewport: `HTTP 200` and "
            "`document.documentElement.scrollWidth <= window.innerWidth`",
            f"- Result: **{passed}/{total} page checks passed**; "
            f"**{extras_passed}/{len(extras)} interaction checks passed**",
            "",
            "| Viewport | Page | Role | HTTP | scrollWidth | innerWidth | Result | Small tap targets (<40px) | Screenshot |",
            "|---|---|---|---|---|---|---|---|---|",
        ]
        for r in results:
            lines.append(
                f"| {r['viewport']} | {r['page']} (`{r['path']}`) | {r['role']} | {r['status']} | "
                f"{r['scrollWidth']} | {r['innerWidth']} | {'PASS' if r['pass'] else 'FAIL'} | "
                f"{r['smallTargetCount']} | [{Path(r['screenshot']).name}]({r['screenshot']}) |"
            )
        lines += ["", "## Interaction checks (360x740)", ""]
        for e in extras:
            lines.append(f"- {'PASS' if e['pass'] else 'FAIL'} — {e['check']} — `{json.dumps(e['detail'])}`")
        failures = [r for r in results if not r["pass"]]
        if failures:
            lines += ["", "## Overflow details", ""]
            for r in failures:
                lines.append(f"### {r['viewport']} {r['page']} — scrollWidth {r['scrollWidth']} > {r['innerWidth']}")
                for o in r["offenders"]:
                    lines.append(f"- `<{o['tag']} class=\"{o['cls']}\" id=\"{o['id']}\">` "
                                 f"left={o['left']} right={o['right']} width={o['width']}")
        small_lines = []
        for r in results:
            if r["smallTargets"]:
                small_lines.append(f"- {r['viewport']} {r['page']}: {r['smallTargetCount']} — "
                                   + "; ".join(f"{t['tag']}.{t['cls']} '{t['text']}' {t['w']}x{t['h']}"
                                               for t in r["smallTargets"][:6]))
        if small_lines:
            lines += ["", "## Tap-target observations (informational, <40px)", ""] + small_lines
        (EVIDENCE_DIR / "layout-results.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

        print(f"\nPages: {passed}/{total} passed; interactions: {extras_passed}/{len(extras)} passed")
        if failures or extras_passed != len(extras):
            sys.exit(1)
    finally:
        if server is not None:
            server.terminate()
            try:
                server.wait(timeout=5)
            except subprocess.TimeoutExpired:
                server.kill()
        with conn.cursor() as cur:
            cur.execute(f"DROP DATABASE IF EXISTS {db_name}")
        conn.close()


if __name__ == "__main__":
    main()
