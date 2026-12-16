import re
import sys

import requests

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:5000"
PASSWORD = "Password123"
ACCOUNTS = {
    "guest": None,
    "student": "maya@university.edu",
    "employer": "hr@brightworks.com",
    "admin": "admin@icp.edu",
}
CHECKS = [
    ("Student dashboard", "get", "/student/dashboard", {"student"}),
    ("Student profile save", "post", "/student/profile", {"student"}),
    ("Apply to a listing", "post", "/applications", {"student"}),
    ("Employer listings", "get", "/employer/listings", {"employer"}),
    ("Create a listing", "post", "/employer/listings/new", {"employer"}),
    ("Publish a listing", "post", "/employer/listings/1/publish", {"employer"}),
    ("Pending employers", "get", "/admin/employers", {"admin"}),
    ("Approve an employer", "post", "/admin/employers/2/approve", {"admin"}),
    ("Account management", "get", "/admin/accounts", {"admin"}),
    ("Suspend an account", "post", "/admin/accounts/2/suspend", {"admin"}),
]


def token_of(session, path):
    page = session.get(BASE + path).text
    found = (re.search(r'name="csrf_token" value="([^"]+)"', page)
             or re.search(r'name="csrf-token" content="([^"]+)"', page))
    return found.group(1) if found else ""


def session_for(email):
    session = requests.Session()
    if email:
        token = token_of(session, "/login")
        session.post(BASE + "/login", data={"email": email, "password": PASSWORD,
                                            "csrf_token": token})
    return session


def outcome(response):
    if response.status_code in (301, 302) and "/login" in response.headers.get("Location", ""):
        return "redirect to login"
    return str(response.status_code)


def main():
    failures = 0
    print(f"| Request | {' | '.join(ACCOUNTS)} |")
    print("|---|" + "---|" * len(ACCOUNTS))
    for label, method, path, allowed in CHECKS:
        cells = []
        for role, email in ACCOUNTS.items():
            session = session_for(email)
            data = {"csrf_token": token_of(session, "/")}
            if role in allowed:
                cells.append("allowed")
                continue
            response = getattr(session, method)(BASE + path, data=data, allow_redirects=False)
            result = outcome(response)
            denied = result in ("redirect to login", "403")
            failures += not denied
            cells.append(("denied: " if denied else "NOT DENIED: ") + result)
        print(f"| {method.upper()} {path} ({label}) | {' | '.join(cells)} |")
    print()
    print("FAIL" if failures else "PASS: every unauthorized request was denied.")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
