import os
import sys
import tempfile
from datetime import datetime

import pytest
from werkzeug.security import generate_password_hash

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from app import create_app
from app.models.application import Application, DuplicateApplicationError
from app.models.application_status_history import ApplicationStatusHistory
from app.models.cv import CV
from app.models.employer_profile import EmployerProfile
from app.models.interview import Interview
from app.models.notification import Notification
from app.models.opportunity import Opportunity
from app.models.saved_opportunity import SavedOpportunity
from app.models.student_profile import StudentProfile
from app.models.user import User

# Registration now requires a strong password; tests use one valid value so
# fixtures can focus on the behaviour under test.
TEST_PASSWORD = "StrongPass123!"


@pytest.fixture
def fake_db(monkeypatch):
    with tempfile.TemporaryDirectory() as upload_dir:
        db = {
            "users": {},
            "profiles": {},
            "cvs": {},
            "applications": {},
            "history": {},
            "interviews": {},
            "employers": {},
            "notifications": {},
            "saved_opportunities": {},
            "upload_dir": upload_dir,
        }

        def find_by_email(email):
            return db["users"].get(email.lower())

        def register(full_name, email, password, role):
            uid = len(db["users"]) + 1
            db["users"][email.lower()] = User(
                uid, full_name, email.lower(),
                generate_password_hash(password), role, "active",
            )
            return uid

        def find_by_id(user_id):
            return next((u for u in db["users"].values() if u.user_id == user_id), None)

        def update_full_name(user_id, full_name):
            for u in db["users"].values():
                if u.user_id == user_id:
                    u.full_name = full_name

        monkeypatch.setattr(User, "find_by_email", staticmethod(find_by_email))
        monkeypatch.setattr(User, "register", staticmethod(register))
        monkeypatch.setattr(User, "find_by_id", staticmethod(find_by_id))
        monkeypatch.setattr(User, "update_full_name", staticmethod(update_full_name))

        def create_empty(user_id):
            pid = len(db["profiles"]) + 1
            db["profiles"][user_id] = StudentProfile(pid, user_id)
            return pid

        def get_by_user(user_id):
            return db["profiles"].get(user_id)

        monkeypatch.setattr(StudentProfile, "create_empty", staticmethod(create_empty))
        monkeypatch.setattr(StudentProfile, "get_by_user", staticmethod(get_by_user))
        monkeypatch.setattr(StudentProfile, "save", lambda self: None)

        def employer_create_pending(user_id, organization_name):
            db["employers"][user_id] = organization_name
            return len(db["employers"])

        monkeypatch.setattr(EmployerProfile, "create_pending", staticmethod(employer_create_pending))

        def cv_get_active(student_profile_id):
            matches = [
                c for c in db["cvs"].values()
                if c.student_profile_id == student_profile_id and c.is_active
            ]
            return matches[-1] if matches else None

        def cv_find_by_id(cv_id):
            return db["cvs"].get(cv_id)

        def cv_store(student_profile_id, file_name, file_bytes, upload_root):
            for c in db["cvs"].values():
                if c.student_profile_id == student_profile_id and c.is_active:
                    c.is_active = False
            cv_id = len(db["cvs"]) + 1
            rel_ref = f"cv/{student_profile_id}/{cv_id}.pdf"
            target_dir = os.path.join(os.path.abspath(upload_root), "cv", str(student_profile_id))
            os.makedirs(target_dir, exist_ok=True)
            with open(os.path.join(target_dir, f"{cv_id}.pdf"), "wb") as fh:
                fh.write(file_bytes)
            cv = CV(
                cv_id=cv_id,
                student_profile_id=student_profile_id,
                file_name=file_name,
                file_type="pdf",
                file_size_bytes=len(file_bytes),
                storage_reference=rel_ref,
                is_active=True,
                uploaded_at=datetime.now(),
            )
            db["cvs"][cv_id] = cv
            return cv

        def cv_remove_active(student_profile_id):
            changed = False
            for c in db["cvs"].values():
                if c.student_profile_id == student_profile_id and c.is_active:
                    c.is_active = False
                    changed = True
            return changed

        def cv_is_accessible_by_employer(cv_id, employer_user_id):
            # Look up any matching application whose opportunity belongs to this employer
            for app_obj in db["applications"].values():
                if app_obj.cv_id == cv_id:
                    opp = Opportunity.find_by_id(app_obj.opportunity_id)
                    if opp is not None:
                        from app.models.employer_profile import EmployerProfile
                        emp = EmployerProfile.find_by_user_id(employer_user_id)
                        if emp is not None and emp.employer_profile_id == opp.employer_profile_id:
                            return True
            return False

        monkeypatch.setattr(CV, "get_active", staticmethod(cv_get_active))
        monkeypatch.setattr(CV, "find_by_id", staticmethod(cv_find_by_id))
        monkeypatch.setattr(CV, "store", staticmethod(cv_store))
        monkeypatch.setattr(CV, "replace", staticmethod(cv_store))
        monkeypatch.setattr(CV, "remove_active", staticmethod(cv_remove_active))
        monkeypatch.setattr(CV, "is_accessible_by_employer", staticmethod(cv_is_accessible_by_employer))

        def hist_add(application_id, old_status, new_status, changed_by,
                     change_note=None, commit=True):
            hid = len(db["history"]) + 1
            user = find_by_id(changed_by)
            db["history"][hid] = ApplicationStatusHistory(
                history_id=hid,
                application_id=application_id,
                changed_by=changed_by,
                old_status=old_status or "",
                new_status=new_status,
                changed_at=datetime.now(),
                change_note=change_note,
                changed_by_name=user.full_name if user else None,
                changed_by_role=user.role if user else None,
            )
            return hid

        def hist_list(application_id):
            return [
                h for h in db["history"].values()
                if h.application_id == application_id
            ]

        monkeypatch.setattr(ApplicationStatusHistory, "add", staticmethod(hist_add))
        monkeypatch.setattr(ApplicationStatusHistory, "list_by_application", staticmethod(hist_list))

        def app_exists(student_profile_id, opportunity_id):
            return any(
                a.student_profile_id == student_profile_id and a.opportunity_id == opportunity_id
                for a in db["applications"].values()
            )

        def app_find_pair(student_profile_id, opportunity_id):
            return next(
                (a for a in db["applications"].values()
                 if a.student_profile_id == student_profile_id and a.opportunity_id == opportunity_id),
                None,
            )

        def app_find_by_id(application_id):
            return db["applications"].get(application_id)

        def app_create(student_profile_id, opportunity_id, cv_id, cover_message, user_id):
            if app_exists(student_profile_id, opportunity_id):
                raise DuplicateApplicationError("You have already applied to this opportunity.")
            aid = len(db["applications"]) + 1
            db["applications"][aid] = Application(
                application_id=aid,
                student_profile_id=student_profile_id,
                opportunity_id=opportunity_id,
                cv_id=cv_id,
                cover_message=cover_message or None,
                current_status="submitted",
                submitted_at=datetime.now(),
            )
            hist_add(aid, "", "submitted", user_id, "Application submitted")
            return aid

        def app_applied_ids(student_profile_id):
            return {
                a.opportunity_id for a in db["applications"].values()
                if a.student_profile_id == student_profile_id
            }

        def app_list_by_student(student_profile_id):
            from app.models.employer_profile import EmployerProfile
            from app.models.opportunity import REMOTE_LABELS, TYPE_LABELS
            items = [
                a for a in db["applications"].values()
                if a.student_profile_id == student_profile_id
            ]
            items.sort(key=lambda a: (a.submitted_at or datetime.min, a.application_id), reverse=True)
            results = []
            for a in items:
                opp = Opportunity.find_by_id(a.opportunity_id)
                emp = EmployerProfile.find_by_id(opp.employer_profile_id) if opp else None
                cv_obj = CV.find_by_id(a.cv_id) if a.cv_id else None
                hist = hist_list(a.application_id)
                updated_at = hist[-1].changed_at if hist else a.submitted_at
                results.append({
                    "application_id": a.application_id,
                    "opportunity_id": a.opportunity_id,
                    "title": opp.title if opp else "Opportunity",
                    "organization_name": emp.organization_name if emp else "Employer",
                    "type_label": TYPE_LABELS.get(opp.type, opp.type or "Opportunity") if opp else "Opportunity",
                    "remote_label": REMOTE_LABELS.get(opp.remote_status, "") if opp else "",
                    "location": (opp.location or "") if opp else "",
                    "opportunity_status": opp.status if opp else "closed",
                    "current_status": a.current_status,
                    "status": a.current_status,
                    "status_label": a.status_label(),
                    "status_badge_class": a.status_badge_class(),
                    "submitted_at": a.submitted_at,
                    "submitted_display": a.submitted_display(),
                    "updated": updated_at.strftime("%d %b %Y") if isinstance(updated_at, datetime) else "Recently",
                    "cv_id": a.cv_id,
                    "cv_file_name": cv_obj.file_name if cv_obj else None,
                    "cover_message": a.cover_message,
                })
            return results

        def app_detail_for_student(application_id, student_profile_id):
            a = db["applications"].get(application_id)
            if a is None or a.student_profile_id != student_profile_id:
                return None
            from app.models.employer_profile import EmployerProfile
            opp = Opportunity.find_by_id(a.opportunity_id)
            emp = EmployerProfile.find_by_id(opp.employer_profile_id) if opp else None
            org = {"organization_name": emp.organization_name} if emp else {}
            cv_obj = CV.find_by_id(a.cv_id) if a.cv_id else None
            return {
                "application": a,
                "opportunity": opp,
                "organization": org,
                "cv": cv_obj,
                "history": hist_list(a.application_id),
                "interviews": Interview.list_by_application(a.application_id),
            }

        monkeypatch.setattr(Application, "exists", staticmethod(app_exists))
        monkeypatch.setattr(Application, "find_by_student_and_opportunity", staticmethod(app_find_pair))
        monkeypatch.setattr(Application, "find_by_id", staticmethod(app_find_by_id))
        monkeypatch.setattr(Application, "create", staticmethod(app_create))
        monkeypatch.setattr(Application, "applied_opportunity_ids", staticmethod(app_applied_ids))
        monkeypatch.setattr(Application, "list_by_student", staticmethod(app_list_by_student))
        monkeypatch.setattr(Application, "find_detail_for_student", staticmethod(app_detail_for_student))
        def app_list_by_opportunity(opportunity_id, status="", sort="newest"):
            from app.models.application import Application
            selected = [a for a in db["applications"].values()
                        if a.opportunity_id == opportunity_id and
                        (not status or a.current_status == status)]
            selected.sort(key=lambda a: (a.submitted_at or datetime.min, a.application_id),
                          reverse=(sort != "oldest"))
            rows = []
            for a in selected:
                profile = next((p for p in db["profiles"].values()
                                if p.student_profile_id == a.student_profile_id), None)
                user = find_by_id(profile.user_id) if profile else None
                cv = CV.find_by_id(a.cv_id) if a.cv_id else None
                rows.append(Application.format_applicant_summary({
                    "application_id": a.application_id,
                    "student_profile_id": a.student_profile_id,
                    "opportunity_id": a.opportunity_id,
                    "current_status": a.current_status,
                    "submitted_at": a.submitted_at,
                    "student_name": user.full_name if user else "Student",
                    "university": profile.university if profile else "",
                    "program": profile.program if profile else "",
                    "graduation_year": profile.graduation_year if profile else None,
                    "cv_id": a.cv_id,
                    "cv_file_name": cv.file_name if cv else None,
                }))
            return rows

        def app_detail_for_employer(application_id, employer_profile_id):
            a = db["applications"].get(application_id)
            opp = Opportunity.find_by_id(a.opportunity_id) if a else None
            if not a or not opp or opp.employer_profile_id != employer_profile_id:
                return None
            profile = next((p for p in db["profiles"].values()
                            if p.student_profile_id == a.student_profile_id), None)
            user = find_by_id(profile.user_id) if profile else None
            return {
                "application": a, "opportunity": opp,
                "student_name": user.full_name if user else "Student",
                "student_user_id": profile.user_id if profile else None,
                "student_profile": profile,
                "cv": CV.find_by_id(a.cv_id) if a.cv_id else None,
                "history": hist_list(a.application_id),
                "interviews": Interview.list_by_application(a.application_id),
            }

        def app_change_status(application_id, new_status, changed_by, change_note=None):
            a = db["applications"].get(application_id)
            if a is None:
                raise ValueError("Application not found.")
            old_status = a.current_status
            if not Application.is_transition_allowed(old_status, new_status):
                raise ValueError("Invalid application status transition.")
            a.current_status = new_status
            hist_add(application_id, old_status, new_status, changed_by, change_note or None)
            return old_status, new_status

        monkeypatch.setattr(Application, "change_status", staticmethod(app_change_status))
        monkeypatch.setattr(Application, "list_by_opportunity", staticmethod(app_list_by_opportunity))
        monkeypatch.setattr(Application, "find_detail_for_employer", staticmethod(app_detail_for_employer))

        def iv_find_by_id(interview_id):
            return db["interviews"].get(interview_id)

        def iv_list_by_application(application_id):
            items = [iv for iv in db["interviews"].values() if iv.application_id == application_id]
            items.sort(key=lambda x: (x.scheduled_at or datetime.min, x.interview_id), reverse=True)
            return items

        def iv_schedule(application_id, scheduled_at, mode, meeting_details=None):
            iid = len(db["interviews"]) + 1
            db["interviews"][iid] = Interview(
                interview_id=iid,
                application_id=application_id,
                scheduled_at=scheduled_at,
                mode=mode,
                meeting_details=meeting_details,
                status="scheduled",
                created_at=datetime.now(),
            )
            return iid

        def iv_reschedule(interview_id, new_scheduled_at, mode, meeting_details=None):
            old = db["interviews"].get(interview_id)
            if old is None:
                raise ValueError("Interview not found.")
            old.status = "rescheduled"
            iid = len(db["interviews"]) + 1
            db["interviews"][iid] = Interview(
                interview_id=iid,
                application_id=old.application_id,
                replaces_interview_id=interview_id,
                scheduled_at=new_scheduled_at,
                mode=mode,
                meeting_details=meeting_details,
                status="scheduled",
                created_at=datetime.now(),
            )
            return iid

        def iv_cancel(interview_id):
            iv = db["interviews"].get(interview_id)
            if iv is not None:
                iv.status = "cancelled"

        monkeypatch.setattr(Interview, "find_by_id", staticmethod(iv_find_by_id))
        monkeypatch.setattr(Interview, "list_by_application", staticmethod(iv_list_by_application))
        monkeypatch.setattr(Interview, "schedule", staticmethod(iv_schedule))
        monkeypatch.setattr(Interview, "reschedule", staticmethod(iv_reschedule))
        monkeypatch.setattr(Interview, "cancel", staticmethod(iv_cancel))
        monkeypatch.setattr(Opportunity, "list_published", staticmethod(lambda: []))
        monkeypatch.setattr(Opportunity, "search", staticmethod(lambda **kwargs: []))

        def saved_exists(student_profile_id, opportunity_id):
            return any(s.student_profile_id == student_profile_id and
                       s.opportunity_id == opportunity_id
                       for s in db["saved_opportunities"].values())

        def saved_find_by_id(saved_id):
            return db["saved_opportunities"].get(saved_id)

        def saved_find_pair(student_profile_id, opportunity_id):
            return next((s for s in db["saved_opportunities"].values()
                         if s.student_profile_id == student_profile_id and
                         s.opportunity_id == opportunity_id), None)

        def saved_save(student_profile_id, opportunity_id):
            from app.models.saved_opportunity import DuplicateSavedOpportunityError
            if saved_exists(student_profile_id, opportunity_id):
                raise DuplicateSavedOpportunityError("This opportunity is already saved.")
            saved_id = max(db["saved_opportunities"], default=0) + 1
            db["saved_opportunities"][saved_id] = SavedOpportunity(
                saved_id, student_profile_id, opportunity_id, datetime.now()
            )
            return saved_id

        def saved_remove(saved_id, student_profile_id):
            item = db["saved_opportunities"].get(saved_id)
            if item is None or item.student_profile_id != student_profile_id:
                return False
            del db["saved_opportunities"][saved_id]
            return True

        def saved_ids(student_profile_id):
            return {s.opportunity_id for s in db["saved_opportunities"].values()
                    if s.student_profile_id == student_profile_id}

        def saved_map(student_profile_id):
            return {s.opportunity_id: s.saved_opportunity_id
                    for s in db["saved_opportunities"].values()
                    if s.student_profile_id == student_profile_id}

        def saved_list(student_profile_id):
            from app.models.opportunity import REMOTE_LABELS, TYPE_LABELS
            items = []
            for s in sorted(db["saved_opportunities"].values(),
                            key=lambda item: (item.saved_at, item.saved_opportunity_id),
                            reverse=True):
                if s.student_profile_id != student_profile_id:
                    continue
                opp = Opportunity.find_by_id(s.opportunity_id)
                emp = EmployerProfile.find_by_id(opp.employer_profile_id) if opp else None
                items.append(SavedOpportunity.format_saved_item(
                    s.saved_opportunity_id, s.opportunity_id, s.saved_at, opp,
                    emp.organization_name if emp else None,
                ))
            return items

        monkeypatch.setattr(SavedOpportunity, "exists", staticmethod(saved_exists))
        monkeypatch.setattr(SavedOpportunity, "find_by_id", staticmethod(saved_find_by_id))
        monkeypatch.setattr(SavedOpportunity, "find_by_student_and_opportunity", staticmethod(saved_find_pair))
        monkeypatch.setattr(SavedOpportunity, "save", staticmethod(saved_save))
        monkeypatch.setattr(SavedOpportunity, "remove", staticmethod(saved_remove))
        monkeypatch.setattr(SavedOpportunity, "saved_opportunity_ids", staticmethod(saved_ids))
        monkeypatch.setattr(SavedOpportunity, "saved_map", staticmethod(saved_map))
        monkeypatch.setattr(SavedOpportunity, "list_by_student", staticmethod(saved_list))

        def notif_create(user_id, notification_type, message):
            nid = len(db["notifications"]) + 1
            db["notifications"][nid] = Notification(
                nid, user_id, message, notification_type,
                datetime(2026, 12, 1, 9, 0, nid % 60), None,
            )
            return nid

        def notif_list(user_id):
            mine = [n for n in db["notifications"].values() if n.user_id == user_id]
            return sorted(mine, key=lambda n: (n.read_at is None, n.created_at), reverse=True)

        def notif_unread(user_id):
            return sum(1 for n in notif_list(user_id) if n.read_at is None)

        def notif_find(notification_id, user_id):
            note = db["notifications"].get(notification_id)
            return note if note and note.user_id == user_id else None

        def notif_mark(notification_id, user_id):
            note = notif_find(notification_id, user_id)
            if note and note.read_at is None:
                note.read_at = datetime(2026, 12, 2, 10, 0)

        def notif_mark_all(user_id):
            unread = [n for n in notif_list(user_id) if n.read_at is None]
            for note in unread:
                note.read_at = datetime(2026, 12, 2, 10, 0)
            return len(unread)

        monkeypatch.setattr(Notification, "create", staticmethod(notif_create))
        monkeypatch.setattr(Notification, "list_for_user", staticmethod(notif_list))
        monkeypatch.setattr(Notification, "unread_count", staticmethod(notif_unread))
        monkeypatch.setattr(Notification, "find_for_user", staticmethod(notif_find))
        monkeypatch.setattr(Notification, "mark_read", staticmethod(notif_mark))
        monkeypatch.setattr(Notification, "mark_all_read", staticmethod(notif_mark_all))

        yield db


def make_app(upload_folder=None):
    app = create_app()
    app.config.update(TESTING=True, SECRET_KEY="test", CSRF_ENABLED=False)
    if upload_folder:
        app.config["UPLOAD_FOLDER"] = upload_folder
    return app


@pytest.fixture
def client(fake_db):
    return make_app(fake_db["upload_dir"]).test_client()


def register_data(**overrides):
    data = {"full_name": "Sara Ali", "email": "sara@example.com", "role": "student",
            "password": TEST_PASSWORD}
    data.update(overrides)
    return data


@pytest.fixture
def student_client(client):
    client.post("/register", data=register_data())
    client.post("/login", data={"email": "sara@example.com", "password": TEST_PASSWORD})
    return client


def sign_in(client, email, password=TEST_PASSWORD):
    return client.post("/login", data={"email": email, "password": password})
