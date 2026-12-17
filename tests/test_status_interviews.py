from datetime import datetime, timedelta

import pytest

from app.models.application import Application
from app.models.application_status_history import ApplicationStatusHistory
from app.models.interview import Interview
from app.models.notification import Notification
from conftest import TEST_PASSWORD, sign_in
from test_applicant_review import (
    _create_employer,
    _create_opportunity,
    _create_student_with_application,
    review_store,  # noqa: F401
)


def _future_str(days=5, hour=14, minute=30):
    dt = (datetime.now() + timedelta(days=days)).replace(
        hour=hour, minute=minute, second=0, microsecond=0
    )
    return dt.strftime("%Y-%m-%dT%H:%M")


def _past_str(days=2):
    dt = (datetime.now() - timedelta(days=days)).replace(
        hour=10, minute=0, second=0, microsecond=0
    )
    return dt.strftime("%Y-%m-%dT%H:%M")


# ---------- FR-22: Update Application Status ----------

def test_valid_status_transition_sequence_records_history_and_notifies(
    client, fake_db, review_store
):
    emp_user, emp = _create_employer(fake_db, review_store)
    opp = _create_opportunity(review_store, emp.employer_profile_id)
    stu_user, _, _, app_obj = _create_student_with_application(fake_db, opp, status="submitted")

    sign_in(client, emp_user.email, TEST_PASSWORD)

    # Submitted -> Under Review
    resp = client.post(
        f"/employer/applications/{app_obj.application_id}/status",
        data={"new_status": "under_review", "change_note": "Strong Python background"},
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert b"Under Review" in resp.data
    assert app_obj.current_status == "under_review"

    # Under Review -> Shortlisted
    resp = client.post(
        f"/employer/applications/{app_obj.application_id}/status",
        data={"new_status": "shortlisted", "change_note": "Invite to technical interview"},
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert app_obj.current_status == "shortlisted"
    assert b"Schedule interview" in resp.data

    # Shortlisted -> Accepted
    resp = client.post(
        f"/employer/applications/{app_obj.application_id}/status",
        data={"new_status": "accepted", "change_note": "Offer extended"},
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert app_obj.current_status == "accepted"

    history = ApplicationStatusHistory.list_by_application(app_obj.application_id)
    assert [h.new_status for h in history] == ["submitted", "under_review", "shortlisted", "accepted"]
    assert all(h.changed_by == emp_user.user_id for h in history[1:])

    notifs = Notification.list_for_user(stu_user.user_id)
    assert len(notifs) == 3
    assert all(n.notification_type == "application_status" for n in notifs)


@pytest.mark.parametrize("start_status,bad_target", [
    ("submitted", "shortlisted"),
    ("submitted", "accepted"),
    ("submitted", "rejected"),
    ("under_review", "accepted"),
    ("under_review", "submitted"),
    ("accepted", "rejected"),
    ("accepted", "shortlisted"),
    ("rejected", "accepted"),
    ("rejected", "under_review"),
])
def test_invalid_and_terminal_status_transitions_are_refused(
    client, fake_db, review_store, start_status, bad_target
):
    emp_user, emp = _create_employer(fake_db, review_store)
    opp = _create_opportunity(review_store, emp.employer_profile_id)
    stu_user, _, _, app_obj = _create_student_with_application(fake_db, opp, status=start_status)
    before_count = len(ApplicationStatusHistory.list_by_application(app_obj.application_id))

    sign_in(client, emp_user.email, TEST_PASSWORD)
    resp = client.post(
        f"/employer/applications/{app_obj.application_id}/status",
        data={"new_status": bad_target, "change_note": "Should fail"},
    )
    assert resp.status_code == 400
    assert b"Cannot transition" in resp.data
    assert app_obj.current_status == start_status
    assert len(ApplicationStatusHistory.list_by_application(app_obj.application_id)) == before_count
    assert Notification.list_for_user(stu_user.user_id) == []


def test_other_employer_cannot_update_status(client, fake_db, review_store):
    _, emp1 = _create_employer(fake_db, review_store, email="e1@co.com", org_name="Org1")
    emp2_user, _ = _create_employer(fake_db, review_store, email="e2@co.com", org_name="Org2")
    opp1 = _create_opportunity(review_store, emp1.employer_profile_id)
    _, _, _, app_obj = _create_student_with_application(fake_db, opp1, status="submitted")

    sign_in(client, emp2_user.email, TEST_PASSWORD)
    resp = client.post(
        f"/employer/applications/{app_obj.application_id}/status",
        data={"new_status": "under_review"},
    )
    assert resp.status_code == 404
    assert app_obj.current_status == "submitted"


# ---------- FR-23: Schedule Interview ----------

def test_schedule_interview_requires_shortlisted_and_future_date(
    client, fake_db, review_store
):
    emp_user, emp = _create_employer(fake_db, review_store)
    opp = _create_opportunity(review_store, emp.employer_profile_id)
    stu_user, _, _, app_obj = _create_student_with_application(fake_db, opp, status="under_review")

    sign_in(client, emp_user.email, TEST_PASSWORD)

    # Not shortlisted -> blocked
    resp = client.post(
        f"/employer/applications/{app_obj.application_id}/interviews/new",
        data={"scheduled_at": _future_str(), "mode": "online", "meeting_details": "https://meet.example.com/1"},
    )
    assert resp.status_code == 400
    assert Interview.list_by_application(app_obj.application_id) == []

    # Shortlist, then try past date -> rejected
    Application.change_status(app_obj.application_id, "shortlisted", emp_user.user_id)
    resp = client.post(
        f"/employer/applications/{app_obj.application_id}/interviews/new",
        data={"scheduled_at": _past_str(), "mode": "online", "meeting_details": "https://meet.example.com/1"},
    )
    assert resp.status_code == 400
    assert b"future" in resp.data
    assert Interview.list_by_application(app_obj.application_id) == []

    # Valid future interview -> saved, notified, visible to student
    resp = client.post(
        f"/employer/applications/{app_obj.application_id}/interviews/new",
        data={
            "scheduled_at": _future_str(days=4),
            "mode": "online",
            "meeting_details": "https://meet.example.com/room42",
        },
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert b"Interview scheduled" in resp.data
    assert b"https://meet.example.com/room42" in resp.data

    interviews = Interview.list_by_application(app_obj.application_id)
    assert len(interviews) == 1
    assert interviews[0].status == "scheduled" and interviews[0].mode == "online"

    notifs = Notification.list_for_user(stu_user.user_id)
    assert any(n.notification_type == "interview_scheduled" for n in notifs)

    # Student sees interview on their application detail page (FR-20 + FR-23)
    client.post("/logout")
    sign_in(client, stu_user.email, TEST_PASSWORD)
    stu_detail = client.get(f"/student/applications/{app_obj.application_id}").data
    assert b"Online interview" in stu_detail
    assert b"https://meet.example.com/room42" in stu_detail


# ---------- FR-24: Reschedule or Cancel Interview ----------

def test_reschedule_and_cancel_interview_keep_history_and_notify(
    client, fake_db, review_store
):
    emp_user, emp = _create_employer(fake_db, review_store)
    opp = _create_opportunity(review_store, emp.employer_profile_id)
    stu_user, _, _, app_obj = _create_student_with_application(fake_db, opp, status="shortlisted")

    sign_in(client, emp_user.email, TEST_PASSWORD)
    client.post(
        f"/employer/applications/{app_obj.application_id}/interviews/new",
        data={"scheduled_at": _future_str(days=3), "mode": "phone", "meeting_details": "+20 100 111 2222"},
    )
    first_iv = Interview.list_by_application(app_obj.application_id)[0]

    # Reschedule with past date -> rejected
    bad_resp = client.post(
        f"/employer/interviews/{first_iv.interview_id}/reschedule",
        data={"scheduled_at": _past_str(), "mode": "in_person", "meeting_details": "HQ"},
    )
    assert bad_resp.status_code == 400
    assert first_iv.status == "scheduled"

    # Valid reschedule -> old marked rescheduled, new scheduled row linked via replaces_interview_id
    ok_resp = client.post(
        f"/employer/interviews/{first_iv.interview_id}/reschedule",
        data={"scheduled_at": _future_str(days=7), "mode": "in_person", "meeting_details": "Office Room 3B"},
        follow_redirects=True,
    )
    assert ok_resp.status_code == 200
    assert b"Interview rescheduled" in ok_resp.data
    assert b"Office Room 3B" in ok_resp.data

    interviews = Interview.list_by_application(app_obj.application_id)
    assert len(interviews) == 2
    newest = next(iv for iv in interviews if iv.status == "scheduled")
    oldest = next(iv for iv in interviews if iv.status == "rescheduled")
    assert newest.replaces_interview_id == oldest.interview_id

    notifs = Notification.list_for_user(stu_user.user_id)
    assert any(n.notification_type == "interview_changed" for n in notifs)

    # Cancel newest scheduled interview -> status cancelled, student notified
    cancel_resp = client.post(
        f"/employer/interviews/{newest.interview_id}/cancel",
        follow_redirects=True,
    )
    assert cancel_resp.status_code == 200
    assert b"Interview cancelled" in cancel_resp.data
    assert newest.status == "cancelled"
    notifs = Notification.list_for_user(stu_user.user_id)
    assert any(n.notification_type == "interview_cancelled" for n in notifs)


def test_student_and_other_employer_cannot_access_interview_routes(
    client, fake_db, review_store
):
    emp1_user, emp1 = _create_employer(fake_db, review_store, email="e1@co.com", org_name="Org1")
    emp2_user, _ = _create_employer(fake_db, review_store, email="e2@co.com", org_name="Org2")
    opp = _create_opportunity(review_store, emp1.employer_profile_id)
    stu_user, _, _, app_obj = _create_student_with_application(fake_db, opp, status="shortlisted")

    sign_in(client, emp1_user.email, TEST_PASSWORD)
    client.post(
        f"/employer/applications/{app_obj.application_id}/interviews/new",
        data={"scheduled_at": _future_str(days=3), "mode": "online"},
    )
    iv = Interview.list_by_application(app_obj.application_id)[0]

    # Other employer gets 404
    client.post("/logout")
    sign_in(client, emp2_user.email, TEST_PASSWORD)
    assert client.post(f"/employer/interviews/{iv.interview_id}/cancel").status_code == 404
    assert iv.status == "scheduled"

    # Student gets 403
    client.post("/logout")
    sign_in(client, stu_user.email, TEST_PASSWORD)
    assert client.get(f"/employer/applications/{app_obj.application_id}/interviews/new").status_code == 403
    assert client.post(f"/employer/interviews/{iv.interview_id}/cancel").status_code == 403
