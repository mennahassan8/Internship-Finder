import pytest

from app.services.notification_service import UnknownNotificationType, notify
from conftest import make_app, register_data, sign_in


@pytest.fixture
def app_ctx(fake_db):
    app = make_app()
    with app.app_context():
        yield fake_db


def test_notify_creates_notification_for_recipient(app_ctx):
    notify(7, "employer_approved", "Your organization was approved.")
    note = app_ctx["notifications"][1]
    assert note.user_id == 7 and note.notification_type == "employer_approved"
    assert note.message == "Your organization was approved." and note.read_at is None


def test_notify_rejects_unknown_type(app_ctx):
    with pytest.raises(UnknownNotificationType):
        notify(7, "party_invite", "Hello")
    assert app_ctx["notifications"] == {}


@pytest.mark.parametrize("user_id,message", [(None, "Hi"), (7, "   ")])
def test_notify_needs_recipient_and_message(app_ctx, user_id, message):
    with pytest.raises(ValueError):
        notify(user_id, "application_status", message)


def test_notify_cleans_and_limits_message(app_ctx):
    notify(7, "application_status", "  Status   changed\n to  Shortlisted  " + "x" * 400)
    message = app_ctx["notifications"][1].message
    assert message.startswith("Status changed to Shortlisted") and len(message) == 255


def test_guest_is_sent_to_login(client):
    resp = client.get("/notifications/")
    assert resp.status_code == 302 and "/login" in resp.headers["Location"]


def test_empty_state(student_client):
    page = student_client.get("/notifications/").data
    assert b"No notifications yet" in page and b"all caught up" in page


def test_unread_listed_first_with_count(student_client, fake_db):
    with student_client.application.app_context():
        notify(1, "application_status", "Older update")
        notify(1, "interview_scheduled", "Interview on Monday")
    fake_db["notifications"][2].read_at = fake_db["notifications"][1].created_at
    page = student_client.get("/notifications/").data.decode()
    assert "1 unread notification." in page
    assert page.index("Older update") < page.index("Interview on Monday")


def test_nav_shows_unread_badge(student_client):
    with student_client.application.app_context():
        notify(1, "application_status", "A")
        notify(1, "application_status", "B")
    page = student_client.get("/student/dashboard").data
    assert b'class="notif-count" aria-label="2 unread">2<' in page


def test_mark_one_as_read(student_client, fake_db):
    with student_client.application.app_context():
        notify(1, "application_status", "Shortlisted")
    resp = student_client.post("/notifications/1/read")
    assert resp.status_code == 302 and fake_db["notifications"][1].read_at is not None


def test_cannot_mark_another_users_notification(client, fake_db):
    client.post("/register", data=register_data())
    client.post("/register", data=register_data(email="omar@example.com"))
    with client.application.app_context():
        notify(1, "application_status", "For Sara only")
    sign_in(client, "omar@example.com")
    assert client.post("/notifications/1/read").status_code == 404
    assert fake_db["notifications"][1].read_at is None
    assert b"For Sara only" not in client.get("/notifications/").data


def test_mark_all_as_read(student_client, fake_db):
    with student_client.application.app_context():
        notify(1, "application_status", "A")
        notify(1, "interview_changed", "B")
    resp = student_client.post("/notifications/read-all", follow_redirects=True)
    assert b"All notifications marked as read." in resp.data
    assert all(n.read_at for n in fake_db["notifications"].values())


def test_mark_read_requires_post(student_client):
    assert student_client.get("/notifications/1/read").status_code == 405


def test_employer_has_notification_center(client):
    client.post("/register", data=register_data(email="hr@co.com", role="employer",
                                                organization_name="Co"))
    sign_in(client, "hr@co.com")
    assert client.get("/notifications/").status_code == 200
