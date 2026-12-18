from datetime import date, datetime, timedelta

import pytest
from werkzeug.security import generate_password_hash

from app.models.employer_profile import EmployerProfile
from app.models.moderation_action import ModerationAction
from app.models.opportunity import Opportunity
from app.models.report import Report
from app.models.user import User
from app.repositories.base_repository import BaseRepository
from app.repositories.opportunity_search_repository import OpportunitySearchRepository
from app.services import moderation_service, notification_service
from conftest import TEST_PASSWORD, make_app, register_data, sign_in


def _switch_user(client, email):
    client.post("/logout")
    return sign_in(client, email)


def _future():
    return date.today() + timedelta(days=20)


def _past():
    return date.today() - timedelta(days=2)


@pytest.fixture
def mod_env(fake_db, monkeypatch):
    """Set up users, employer profiles, and in-memory opportunities alongside fake_db."""
    admin = User(100, "Admin User", "admin@icp.edu",
                 generate_password_hash(TEST_PASSWORD), "admin", "active")
    fake_db["users"]["admin@icp.edu"] = admin

    profiles = {}
    opps = {}
    opp_counter = {"next": 1}

    def add_employer(user_id, email, full_name, org_name, status="approved"):
        u = User(user_id, full_name, email.lower(),
                 generate_password_hash(TEST_PASSWORD), "employer", "active")
        fake_db["users"][email.lower()] = u
        pid = len(profiles) + 10  # distinct from user_id to verify employer user_id lookup
        profiles[pid] = EmployerProfile(
            employer_profile_id=pid,
            user_id=user_id,
            organization_name=org_name,
            industry="Software & Technology",
            location="Cairo, Egypt",
            verification_status=status,
        )
        return u, profiles[pid]

    def add_opp(employer_profile_id, title="Backend Intern", status="published", deadline=None):
        oid = opp_counter["next"]
        opp_counter["next"] += 1
        opps[oid] = Opportunity(
            opportunity_id=oid,
            employer_profile_id=employer_profile_id,
            title=title,
            description=(
                "Work with our engineering team to build APIs, write tests, "
                "and ship features for students each week."
            ),
            type="internship",
            location="Cairo, Egypt",
            remote_status="on_site",
            eligibility="3rd-year students",
            required_skills="Python, SQL",
            application_instructions="Apply via ICP with your CV.",
            deadline=deadline or _future(),
            status=status,
            published_at=datetime(2026, 12, 1, 10, 0) if status == "published" else None,
        )
        return opps[oid]

    def find_profile_by_user(user_id):
        return next((p for p in profiles.values() if p.user_id == user_id), None)

    def find_profile_by_id(pid):
        return profiles.get(pid)

    def find_opp_by_id(oid):
        return opps.get(oid)

    def list_by_employer(employer_profile_id):
        return [o for o in opps.values()
                if o.employer_profile_id == employer_profile_id and o.status != "archived"]

    def _bundle(opp):
        emp = profiles[opp.employer_profile_id]
        return {
            "opportunity": opp,
            "organization": {
                "employer_profile_id": emp.employer_profile_id,
                "user_id": emp.user_id,
                "organization_name": emp.organization_name,
                "description": emp.description,
                "industry": emp.industry,
                "location": emp.location,
                "website": emp.website,
                "organization_size": emp.organization_size,
                "contact_email": emp.contact_email,
                "contact_phone": emp.contact_phone,
            },
        }

    def list_published():
        return [_bundle(o) for o in opps.values() if o.is_open()]

    def search(q="", **_kwargs):
        items = [_bundle(o) for o in opps.values() if o.is_open()]
        if q:
            items = [i for i in items if q.lower() in i["opportunity"].title.lower()]
        return items

    def find_public(oid):
        opp = opps.get(oid)
        if opp is None or opp.status in ("draft", "archived", "hidden"):
            return None
        return _bundle(opp)

    monkeypatch.setattr(EmployerProfile, "find_by_user_id", staticmethod(find_profile_by_user))
    monkeypatch.setattr(EmployerProfile, "find_by_id", staticmethod(find_profile_by_id))
    monkeypatch.setattr(Opportunity, "find_by_id", staticmethod(find_opp_by_id))
    monkeypatch.setattr(Opportunity, "list_by_employer", staticmethod(list_by_employer))
    monkeypatch.setattr(Opportunity, "list_published", staticmethod(list_published))
    monkeypatch.setattr(Opportunity, "search", staticmethod(search))
    monkeypatch.setattr(Opportunity, "find_public", staticmethod(find_public))
    monkeypatch.setattr(OpportunitySearchRepository, "list_published", staticmethod(list_published))
    monkeypatch.setattr(OpportunitySearchRepository, "search", staticmethod(search))
    monkeypatch.setattr(OpportunitySearchRepository, "find_public", staticmethod(find_public))
    monkeypatch.setattr(
        Opportunity, "set_status",
        lambda self, st, *, db=None, commit=True: setattr(self, "status", st),
    )

    # Refresh the fake connection so it can also snapshot opps from mod_env.
    orig_connection = BaseRepository._default_connection

    def tx_with_opps():
        tx = orig_connection()
        tx._opp_snap.update({o: o.status for o in opps.values()})
        return tx

    monkeypatch.setattr(
        BaseRepository, "_default_connection", staticmethod(tx_with_opps)
    )

    emp_user, emp_profile = add_employer(20, "hr@brightworks.com", "Brightworks HR", "Brightworks")
    other_emp_user, other_emp_profile = add_employer(21, "hr@other.com", "Other HR", "OtherCo")
    pub_opp = add_opp(emp_profile.employer_profile_id, title="Backend Intern", status="published")

    return {
        "db": fake_db,
        "client": make_app(fake_db["upload_dir"]).test_client(),
        "emp_user": emp_user,
        "emp_profile": emp_profile,
        "other_emp_user": other_emp_user,
        "other_emp_profile": other_emp_profile,
        "pub_opp": pub_opp,
        "add_opp": add_opp,
        "opps": opps,
    }


# ---------- FR-27: Report Opportunity ----------

def test_guest_cannot_report_and_sees_no_report_button(mod_env):
    client = mod_env["client"]
    opp = mod_env["pub_opp"]

    detail_resp = client.get(f"/opportunities/{opp.opportunity_id}")
    assert detail_resp.status_code == 200
    assert b"Report listing" not in detail_resp.data

    get_resp = client.get(f"/opportunities/{opp.opportunity_id}/report")
    assert get_resp.status_code == 302 and "/login" in get_resp.headers["Location"]

    post_resp = client.post(
        f"/opportunities/{opp.opportunity_id}/report",
        data={"reason": "suspicious_scam"},
    )
    assert post_resp.status_code == 302 and "/login" in post_resp.headers["Location"]
    assert mod_env["db"]["reports"] == {}


def test_student_reports_listing_with_confirmation(mod_env):
    client = mod_env["client"]
    opp = mod_env["pub_opp"]
    client.post("/register", data=register_data())
    sign_in(client, "sara@example.com")

    detail = client.get(f"/opportunities/{opp.opportunity_id}")
    assert b"Report listing" in detail.data

    form_page = client.get(f"/opportunities/{opp.opportunity_id}/report")
    assert form_page.status_code == 200

    resp = client.post(
        f"/opportunities/{opp.opportunity_id}/report",
        data={
            "reason": "suspicious_scam",
            "description": "This listing asks applicants to pay an upfront fee.",
        },
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert b"Your report has been submitted" in resp.data
    assert len(mod_env["db"]["reports"]) == 1
    rep = mod_env["db"]["reports"][1]
    assert rep.status == "open"
    assert rep.reason == "suspicious_scam"
    assert rep.opportunity_id == opp.opportunity_id


@pytest.mark.parametrize("bad_data", [
    {"reason": ""},
    {"reason": "totally_forged_reason"},
    {"reason": "other", "description": "short"},
    {"reason": "other", "description": "asdfghjklqwerty"},
    {"reason": "other", "description": "<script>alert(1)</script>"},
])
def test_invalid_report_is_rejected_and_nothing_stored(mod_env, bad_data):
    client = mod_env["client"]
    opp = mod_env["pub_opp"]
    client.post("/register", data=register_data())
    sign_in(client, "sara@example.com")

    resp = client.post(f"/opportunities/{opp.opportunity_id}/report", data=bad_data)
    assert resp.status_code == 400
    assert mod_env["db"]["reports"] == {}


def test_owner_cannot_report_own_listing(mod_env):
    client = mod_env["client"]
    opp = mod_env["pub_opp"]
    sign_in(client, "hr@brightworks.com")

    detail = client.get(f"/opportunities/{opp.opportunity_id}")
    assert b"Report listing" not in detail.data

    resp = client.post(
        f"/opportunities/{opp.opportunity_id}/report",
        data={"reason": "other"},
        follow_redirects=True,
    )
    assert b"cannot report your own listing" in resp.data
    assert mod_env["db"]["reports"] == {}


def test_duplicate_open_report_is_refused(mod_env):
    client = mod_env["client"]
    opp = mod_env["pub_opp"]
    client.post("/register", data=register_data())
    sign_in(client, "sara@example.com")

    client.post(f"/opportunities/{opp.opportunity_id}/report", data={"reason": "misleading_information"})
    resp = client.post(
        f"/opportunities/{opp.opportunity_id}/report",
        data={"reason": "misleading_information"},
        follow_redirects=True,
    )
    assert b"already have an open report" in resp.data
    assert len(mod_env["db"]["reports"]) == 1


def test_cannot_report_nonpublic_listing(mod_env):
    client = mod_env["client"]
    draft = mod_env["add_opp"](mod_env["emp_profile"].employer_profile_id, title="Secret Draft", status="draft")
    hidden = mod_env["add_opp"](mod_env["emp_profile"].employer_profile_id, title="Hidden Role", status="hidden")
    client.post("/register", data=register_data())
    sign_in(client, "sara@example.com")

    assert client.get(f"/opportunities/{draft.opportunity_id}/report").status_code == 404
    assert client.post(f"/opportunities/{hidden.opportunity_id}/report", data={"reason": "other"}).status_code == 404


# ---------- FR-28: Review Reports and Moderate Listings ----------

def test_non_admin_cannot_access_moderation_routes(mod_env):
    client = mod_env["client"]
    opp = mod_env["pub_opp"]
    client.post("/register", data=register_data())
    sign_in(client, "sara@example.com")
    client.post(f"/opportunities/{opp.opportunity_id}/report", data={"reason": "suspicious_scam"})

    for role_email in ("sara@example.com", "hr@brightworks.com"):
        _switch_user(client, role_email)
        assert client.get("/admin/reports").status_code == 403
        assert client.get("/admin/reports/1").status_code == 403
        assert client.post("/admin/reports/1/hide").status_code == 403
        assert client.post("/admin/reports/1/dismiss").status_code == 403

    client.post("/logout")
    assert client.get("/admin/reports").status_code == 302


def test_admin_queue_empty_and_populated_order(mod_env):
    client = mod_env["client"]
    opp = mod_env["pub_opp"]
    client.post("/register", data=register_data(email="sara@example.com", full_name="Sara Ali"))
    client.post("/register", data=register_data(email="omar@example.com", full_name="Omar Adel"))

    sign_in(client, "admin@icp.edu")
    empty_page = client.get("/admin/reports").data
    assert b"No open reports" in empty_page

    _switch_user(client, "sara@example.com")
    client.post(f"/opportunities/{opp.opportunity_id}/report", data={"reason": "other"})
    _switch_user(client, "omar@example.com")
    client.post(f"/opportunities/{opp.opportunity_id}/report", data={"reason": "suspicious_scam"})

    # Listing stays visible while reports are open
    assert Opportunity.find_public(opp.opportunity_id) is not None

    _switch_user(client, "admin@icp.edu")
    page = client.get("/admin/reports").data.decode()
    assert page.index("Omar Adel") < page.index("Sara Ali")


def test_admin_hide_listing_updates_status_resolves_all_open_logs_and_notifies_employer_user(mod_env):
    client = mod_env["client"]
    opp = mod_env["pub_opp"]
    emp_user = mod_env["emp_user"]

    client.post("/register", data=register_data(email="sara@example.com", full_name="Sara Ali"))
    client.post("/register", data=register_data(email="omar@example.com", full_name="Omar Adel"))
    _switch_user(client, "sara@example.com")
    client.post(f"/opportunities/{opp.opportunity_id}/report", data={"reason": "suspicious_scam"})
    _switch_user(client, "omar@example.com")
    client.post(f"/opportunities/{opp.opportunity_id}/report", data={"reason": "misleading_information"})

    _switch_user(client, "admin@icp.edu")
    resp = client.post(
        "/admin/reports/1/hide",
        data={"note": "Confirmed scam payment request."},
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert b"Listing hidden and employer notified." in resp.data
    assert opp.status == "hidden"

    # Disappears from search and public details
    assert Opportunity.search() == []
    assert Opportunity.find_public(opp.opportunity_id) is None
    assert client.get(f"/opportunities/{opp.opportunity_id}").status_code == 404

    # Both open reports for the hidden listing are resolved as actioned
    assert mod_env["db"]["reports"][1].status == "actioned"
    assert mod_env["db"]["reports"][1].resolved_at is not None
    assert mod_env["db"]["reports"][2].status == "actioned"

    # ModerationAction recorded with exact Rozina action type and IDs
    actions = mod_env["db"]["moderation_actions"]
    assert len(actions) == 1
    assert actions[0]["action_type"] == "hide_listing"
    assert actions[0]["admin_id"] == 100
    assert actions[0]["opportunity_id"] == opp.opportunity_id
    assert actions[0]["report_id"] == 1
    assert actions[0]["action_note"] == "Confirmed scam payment request."

    # Employer notified using user_id (20), NOT employer_profile_id (10)
    notes = list(mod_env["db"]["notifications"].values())
    assert len(notes) == 1
    assert notes[0].user_id == emp_user.user_id
    assert notes[0].user_id != mod_env["emp_profile"].employer_profile_id
    assert notes[0].notification_type == "listing_hidden"
    assert opp.title in notes[0].message


def test_admin_dismiss_report_keeps_listing_visible_and_logs(mod_env):
    client = mod_env["client"]
    opp = mod_env["pub_opp"]
    client.post("/register", data=register_data())
    _switch_user(client, "sara@example.com")
    client.post(f"/opportunities/{opp.opportunity_id}/report", data={"reason": "other"})

    _switch_user(client, "admin@icp.edu")
    resp = client.post(
        "/admin/reports/1/dismiss",
        data={"note": "Verified legitimate employer."},
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert b"Report dismissed." in resp.data
    assert opp.status == "published"
    assert Opportunity.find_public(opp.opportunity_id) is not None
    assert mod_env["db"]["reports"][1].status == "dismissed"
    assert mod_env["db"]["notifications"] == {}

    actions = mod_env["db"]["moderation_actions"]
    assert len(actions) == 1
    assert actions[0]["action_type"] == "dismiss_report"
    assert actions[0]["report_id"] == 1
    assert actions[0]["opportunity_id"] == opp.opportunity_id


def test_resolved_report_cannot_be_acted_on_twice(mod_env):
    client = mod_env["client"]
    opp = mod_env["pub_opp"]
    client.post("/register", data=register_data())
    _switch_user(client, "sara@example.com")
    client.post(f"/opportunities/{opp.opportunity_id}/report", data={"reason": "other"})

    _switch_user(client, "admin@icp.edu")
    client.post("/admin/reports/1/dismiss")
    resp = client.post("/admin/reports/1/hide", follow_redirects=True)
    assert b"already been resolved" in resp.data
    assert opp.status == "published"
    assert len(mod_env["db"]["moderation_actions"]) == 1
    assert mod_env["db"]["notifications"] == {}


def test_invalid_admin_note_is_rejected(mod_env):
    client = mod_env["client"]
    opp = mod_env["pub_opp"]
    client.post("/register", data=register_data())
    _switch_user(client, "sara@example.com")
    client.post(f"/opportunities/{opp.opportunity_id}/report", data={"reason": "other"})

    _switch_user(client, "admin@icp.edu")
    resp = client.post("/admin/reports/1/hide", data={"note": "<b>bad</b>"})
    assert resp.status_code == 400
    assert mod_env["db"]["reports"][1].status == "open"
    assert opp.status == "published"


def test_hide_transaction_rolls_back_on_mid_tx_failure(mod_env, monkeypatch):
    client = mod_env["client"]
    opp = mod_env["pub_opp"]
    client.post("/register", data=register_data())
    _switch_user(client, "sara@example.com")
    client.post(f"/opportunities/{opp.opportunity_id}/report", data={"reason": "suspicious_scam"})

    def boom(*_args, **_kwargs):
        raise RuntimeError("Simulated DB failure")

    monkeypatch.setattr(moderation_service, "notify", boom)

    _switch_user(client, "admin@icp.edu")
    with pytest.raises(RuntimeError):
        client.post("/admin/reports/1/hide")

    # Everything rolled back cleanly
    assert mod_env["db"]["reports"][1].status == "open"
    assert mod_env["db"]["reports"][1].resolved_at is None
    assert opp.status == "published"
    assert mod_env["db"]["moderation_actions"] == []
    assert mod_env["db"]["notifications"] == {}


def test_employer_sees_hidden_listing_readonly_and_cannot_modify(mod_env):
    client = mod_env["client"]
    hidden = mod_env["add_opp"](mod_env["emp_profile"].employer_profile_id, title="Flagged Role", status="hidden")
    sign_in(client, "hr@brightworks.com")

    manager = client.get("/employer/listings").data
    assert b"Flagged Role" in manager
    assert b"Hidden" in manager
    assert b"hidden by an administrator" in manager

    assert client.get(f"/employer/listings/{hidden.opportunity_id}/edit", follow_redirects=True).status_code == 200
    assert b"Only drafts and published listings can be edited." in client.get(
        f"/employer/listings/{hidden.opportunity_id}/edit", follow_redirects=True
    ).data
    assert b"Only a draft can be published." in client.post(
        f"/employer/listings/{hidden.opportunity_id}/publish", follow_redirects=True
    ).data
    assert b"Only a published listing can be closed." in client.post(
        f"/employer/listings/{hidden.opportunity_id}/close", follow_redirects=True
    ).data
    assert b"Only drafts and closed listings can be archived." in client.post(
        f"/employer/listings/{hidden.opportunity_id}/archive", follow_redirects=True
    ).data
    assert hidden.status == "hidden"


# ---------- Search Leakage SQL Verification (FR-12, FR-13, FR-28) ----------

def test_public_sql_queries_exclude_hidden_draft_archived_closed_and_expired(monkeypatch):
    """Verify real Opportunity.search / list_published / find_public SQL filters."""
    rows = [
        {"opportunity_id": 1, "employer_profile_id": 1, "title": "Open Pub", "status": "published",
         "deadline": _future(), "type": "internship", "location": "Cairo", "remote_status": "on_site",
         "description": None, "eligibility": None, "required_skills": "Python",
         "application_instructions": None, "published_at": datetime.now(), "created_at": None, "updated_at": None,
         "profile_employer_profile_id": 1, "organization_user_id": 20, "organization_name": "Org",
         "organization_description": None, "organization_industry": None, "organization_location": None,
         "organization_website": None, "organization_size": None, "contact_email": None, "contact_phone": None},
        {"opportunity_id": 2, "employer_profile_id": 1, "title": "Expired Pub", "status": "published",
         "deadline": _past(), "type": "internship", "location": "Cairo", "remote_status": "on_site",
         "description": None, "eligibility": None, "required_skills": "Python",
         "application_instructions": None, "published_at": datetime.now(), "created_at": None, "updated_at": None,
         "profile_employer_profile_id": 1, "organization_user_id": 20, "organization_name": "Org",
         "organization_description": None, "organization_industry": None, "organization_location": None,
         "organization_website": None, "organization_size": None, "contact_email": None, "contact_phone": None},
        {"opportunity_id": 3, "employer_profile_id": 1, "title": "Draft", "status": "draft",
         "deadline": _future(), "type": "internship", "location": "Cairo", "remote_status": "on_site",
         "description": None, "eligibility": None, "required_skills": "Python",
         "application_instructions": None, "published_at": None, "created_at": None, "updated_at": None,
         "profile_employer_profile_id": 1, "organization_user_id": 20, "organization_name": "Org",
         "organization_description": None, "organization_industry": None, "organization_location": None,
         "organization_website": None, "organization_size": None, "contact_email": None, "contact_phone": None},
        {"opportunity_id": 4, "employer_profile_id": 1, "title": "Closed", "status": "closed",
         "deadline": _future(), "type": "internship", "location": "Cairo", "remote_status": "on_site",
         "description": None, "eligibility": None, "required_skills": "Python",
         "application_instructions": None, "published_at": datetime.now(), "created_at": None, "updated_at": None,
         "profile_employer_profile_id": 1, "organization_user_id": 20, "organization_name": "Org",
         "organization_description": None, "organization_industry": None, "organization_location": None,
         "organization_website": None, "organization_size": None, "contact_email": None, "contact_phone": None},
        {"opportunity_id": 5, "employer_profile_id": 1, "title": "Archived", "status": "archived",
         "deadline": _future(), "type": "internship", "location": "Cairo", "remote_status": "on_site",
         "description": None, "eligibility": None, "required_skills": "Python",
         "application_instructions": None, "published_at": datetime.now(), "created_at": None, "updated_at": None,
         "profile_employer_profile_id": 1, "organization_user_id": 20, "organization_name": "Org",
         "organization_description": None, "organization_industry": None, "organization_location": None,
         "organization_website": None, "organization_size": None, "contact_email": None, "contact_phone": None},
        {"opportunity_id": 6, "employer_profile_id": 1, "title": "Hidden", "status": "hidden",
         "deadline": _future(), "type": "internship", "location": "Cairo", "remote_status": "on_site",
         "description": None, "eligibility": None, "required_skills": "Python",
         "application_instructions": None, "published_at": datetime.now(), "created_at": None, "updated_at": None,
         "profile_employer_profile_id": 1, "organization_user_id": 20, "organization_name": "Org",
         "organization_description": None, "organization_industry": None, "organization_location": None,
         "organization_website": None, "organization_size": None, "contact_email": None, "contact_phone": None},
    ]

    class _FakeCur:
        def __init__(self):
            self._res = []

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def execute(self, sql, params=()):
            today = date.today()
            if "o.status = 'published'" in sql and "CURDATE()" in sql:
                self._res = [
                    r for r in rows
                    if r["status"] == "published" and (r["deadline"] is None or r["deadline"] >= today)
                ]
            elif "o.opportunity_id = %s AND o.status NOT IN ('draft', 'archived', 'hidden')" in sql:
                oid = params[0]
                self._res = [
                    r for r in rows
                    if r["opportunity_id"] == oid and r["status"] not in ("draft", "archived", "hidden")
                ]
            else:
                raise AssertionError(f"Unexpected SQL filter: {sql}")

        def fetchall(self):
            return list(self._res)

        def fetchone(self):
            return self._res[0] if self._res else None

    class _FakeDb:
        def cursor(self):
            return _FakeCur()

    monkeypatch.setattr("app.models.opportunity.get_db", lambda: _FakeDb())

    search_results = Opportunity.search()
    assert [r["opportunity"].opportunity_id for r in search_results] == [1]

    pub_results = Opportunity.list_published()
    assert [r["opportunity"].opportunity_id for r in pub_results] == [1]

    assert Opportunity.find_public(1) is not None
    assert Opportunity.find_public(4) is not None  # closed stays viewable
    assert Opportunity.find_public(3) is None  # draft hidden
    assert Opportunity.find_public(5) is None  # archived hidden
    assert Opportunity.find_public(6) is None  # hidden hidden
