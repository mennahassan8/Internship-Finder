import inspect
import os
import sys
import tempfile
from datetime import date, datetime, timedelta

import pytest
from werkzeug.security import generate_password_hash

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from app import create_app
from app.models.application import (
    Application,
    ApplicationWithdrawalError,
    DuplicateApplicationError,
)
from app.models.application_status_history import ApplicationStatusHistory
from app.models.cv import CV
from app.models.employer_profile import EmployerProfile
from app.models.interview import Interview
from app.models.moderation_action import ModerationAction
from app.models.notification import Notification
from app.models.opportunity import Opportunity
from app.models.report import Report
from app.models.saved_opportunity import SavedOpportunity
from app.models.student_profile import StudentProfile
from app.models.user import User
from app.repositories.application_repository import ApplicationRepository
from app.repositories.application_status_history_repository import (
    ApplicationStatusHistoryRepository,
)
from app.repositories.base_repository import BaseRepository
from app.repositories.cv_repository import CVRepository
from app.repositories.employer_profile_repository import EmployerProfileRepository
from app.repositories.interview_repository import InterviewRepository
from app.repositories.moderation_action_repository import ModerationActionRepository
from app.repositories.opportunity_repository import OpportunityRepository
from app.repositories.opportunity_search_repository import OpportunitySearchRepository
from app.repositories.report_repository import ReportRepository
from app.repositories.saved_opportunity_repository import SavedOpportunityRepository
from app.repositories.notification_repository import NotificationRepository
from app.repositories.student_profile_repository import StudentProfileRepository
from app.repositories.user_repository import UserRepository
from app.services import moderation_service

# Registration now requires a strong password; tests use one valid value so
# fixtures can focus on the behaviour under test.
TEST_PASSWORD = "StrongPass123!"


# Legacy tests patch model static methods. Controllers now call repositories,
# so mirror each of those patches onto the matching repository method(s) too.
_MODEL_TO_REPO = {
    (Application, "change_status"): ((ApplicationRepository, "change_status"),),
    (Application, "exists"): ((ApplicationRepository, "exists"),),
    (Application, "find_by_student_and_opportunity"): (
        (ApplicationRepository, "find_by_student_and_opportunity"),
    ),
    (Application, "find_by_id"): ((ApplicationRepository, "get_by_id"),),
    (Application, "create"): ((ApplicationRepository, "create"),),
    (Application, "applied_opportunity_ids"): (
        (ApplicationRepository, "applied_opportunity_ids"),
    ),
    (Application, "list_by_student"): ((ApplicationRepository, "list_by_student"),),
    (Application, "find_detail_for_student"): (
        (ApplicationRepository, "find_detail_for_student"),
    ),
    (Application, "recent_for_dashboard"): (
        (ApplicationRepository, "recent_for_dashboard"),
    ),
    (Application, "list_by_opportunity"): (
        (ApplicationRepository, "list_by_opportunity"),
    ),
    (Application, "find_detail_for_employer"): (
        (ApplicationRepository, "find_detail_for_employer"),
    ),
    (Application, "withdraw"): ((ApplicationRepository, "withdraw"),),
    (ApplicationStatusHistory, "add"): (
        (ApplicationStatusHistoryRepository, "add"),
    ),
    (ApplicationStatusHistory, "list_by_application"): (
        (ApplicationStatusHistoryRepository, "list_by_application"),
    ),
    (CV, "get_active"): ((CVRepository, "get_active"),),
    (CV, "find_by_id"): ((CVRepository, "get_by_id"),),
    (CV, "store"): ((CVRepository, "store"),),
    (CV, "replace"): ((CVRepository, "replace"),),
    (CV, "remove_active"): ((CVRepository, "remove_active"),),
    (CV, "is_accessible_by_employer"): (
        (CVRepository, "is_accessible_by_employer"),
    ),
    (Interview, "find_by_id"): ((InterviewRepository, "get_by_id"),),
    (Interview, "list_by_application"): (
        (InterviewRepository, "list_by_application"),
    ),
    (Interview, "schedule"): ((InterviewRepository, "schedule"),),
    (Interview, "reschedule"): ((InterviewRepository, "reschedule"),),
    (Interview, "cancel"): ((InterviewRepository, "cancel"),),
    (EmployerProfile, "find_by_user_id"): ((EmployerProfileRepository, "get_by_user_id"),),
    (EmployerProfile, "find_by_id"): ((EmployerProfileRepository, "get_by_id"),),
    (EmployerProfile, "create"): ((EmployerProfileRepository, "create"),),
    (EmployerProfile, "update"): ((EmployerProfileRepository, "update_by_user_id"),),
    (Opportunity, "create_draft"): ((OpportunityRepository, "create_draft"),),
    (Opportunity, "find_by_id"): ((OpportunityRepository, "get_by_id"),),
    (Opportunity, "list_by_employer"): ((OpportunityRepository, "list_by_employer"),),
    (Opportunity, "list_archived_by_employer"): (
        (OpportunityRepository, "list_archived_by_employer"),
    ),
    (Opportunity, "update"): ((OpportunityRepository, "update"),),
    (Opportunity, "publish"): ((OpportunityRepository, "publish"),),
    (Opportunity, "set_status"): ((OpportunityRepository, "set_status"),),
    (Opportunity, "list_published"): (
        (OpportunityRepository, "list_published"),
        (OpportunitySearchRepository, "list_published"),
    ),
    (Opportunity, "find_public"): (
        (OpportunityRepository, "find_public"),
        (OpportunitySearchRepository, "find_public"),
    ),
    (Opportunity, "build_search_query"): (
        (OpportunityRepository, "build_search_query"),
        (OpportunitySearchRepository, "build_search_query"),
    ),
    (Opportunity, "search"): (
        (OpportunityRepository, "search"),
        (OpportunitySearchRepository, "search"),
    ),
    (Report, "create"): ((ReportRepository, "create"),),
    (Report, "find_by_id"): ((ReportRepository, "get_by_id"),),
    (Report, "has_open_report"): ((ReportRepository, "has_open_report"),),
    (Report, "list_open"): ((ReportRepository, "list_open"),),
    (Report, "find_detail"): ((ReportRepository, "find_detail"),),
    (Report, "resolve"): ((ReportRepository, "resolve"),),
    (Report, "resolve_open_for_opportunity"): (
        (ReportRepository, "resolve_open_for_opportunity"),
    ),
    (ModerationAction, "record"): ((ModerationActionRepository, "record"),),
    (ModerationAction, "list_recent"): ((ModerationActionRepository, "list_recent"),),
    (SavedOpportunity, "exists"): ((SavedOpportunityRepository, "exists"),),
    (SavedOpportunity, "find_by_id"): ((SavedOpportunityRepository, "find_by_id"),),
    (SavedOpportunity, "find_by_student_and_opportunity"): (
        (SavedOpportunityRepository, "find_by_student_and_opportunity"),
    ),
    (SavedOpportunity, "save"): ((SavedOpportunityRepository, "save"),),
    (SavedOpportunity, "remove"): ((SavedOpportunityRepository, "remove"),),
    (SavedOpportunity, "saved_opportunity_ids"): (
        (SavedOpportunityRepository, "saved_opportunity_ids"),
    ),
    (SavedOpportunity, "saved_map"): ((SavedOpportunityRepository, "saved_map"),),
    (SavedOpportunity, "list_by_student"): ((SavedOpportunityRepository, "list_by_student"),),
    (User, "register"): ((UserRepository, "create"),),
    (User, "find_by_email"): ((UserRepository, "find_by_email"),),
    (User, "find_by_id"): ((UserRepository, "get_by_id"),),
    (User, "list_accounts"): ((UserRepository, "list_accounts"),),
    (User, "set_status"): ((UserRepository, "set_status"),),
    (User, "update_full_name"): ((UserRepository, "update_full_name"),),
    (StudentProfile, "get_by_user"): ((StudentProfileRepository, "get_by_user_id"),),
    (StudentProfile, "create_empty"): ((StudentProfileRepository, "create_empty"),),
    (StudentProfile, "save"): ((StudentProfileRepository, "update"),),
    (Notification, "create"): ((NotificationRepository, "create"),),
    (Notification, "list_for_user"): ((NotificationRepository, "list_for_user"),),
    (Notification, "unread_count"): ((NotificationRepository, "unread_count"),),
    (Notification, "find_for_user"): ((NotificationRepository, "find_for_user"),),
    (Notification, "mark_read"): ((NotificationRepository, "mark_read"),),
    (Notification, "mark_all_read"): ((NotificationRepository, "mark_all_read"),),
}


def _repo_fake(original, value):
    """Adapt a model fake so it can also be called through a repository."""
    if isinstance(original, staticmethod):
        return value if isinstance(value, staticmethod) else staticmethod(value)
    fn = value.__func__ if isinstance(value, staticmethod) else value

    def adapted(repo_self, *args, **kwargs):
        # repo_self is the repository; the first argument is the domain object.
        return fn(args[0], *args[1:], **kwargs) if args else fn(repo_self, **kwargs)

    return adapted


_NOTSET = object()


class _MirroringMonkeypatch:
    """pytest monkeypatch wrapper that mirrors legacy model fakes to repos."""

    def __init__(self, native):
        self._native = native

    def setattr(self, target, name, value=_NOTSET, raising=True):
        if isinstance(target, str) and value is _NOTSET:
            # Native form: setattr("module.attr", replacement).
            self._native.setattr(target, name, raising=raising)
            return
        original = inspect.getattr_static(target, name, None)
        self._native.setattr(target, name, value, raising=raising)
        repo_targets = _MODEL_TO_REPO.get((target, name))
        if repo_targets is not None and raising:
            for repo_cls, repo_attr in repo_targets:
                self._native.setattr(
                    repo_cls, repo_attr,
                    _repo_fake(original, value), raising=False,
                )

    def __getattr__(self, name):
        return getattr(self._native, name)


@pytest.fixture
def monkeypatch():
    with pytest.MonkeyPatch.context() as native:
        yield _MirroringMonkeypatch(native)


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
            "employer_profiles": {},
            "opportunities": {},
            "notifications": {},
            "reports": {},
            "moderation_actions": [],
            "saved_opportunities": {},
            "upload_dir": upload_dir,
        }
        db_state = db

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
            eid = max(db["employer_profiles"], default=0) + 1
            db["employer_profiles"][eid] = EmployerProfile(
                employer_profile_id=eid,
                user_id=user_id,
                organization_name=organization_name,
                verification_status="pending",
            )
            return eid

        def emp_find_by_id(employer_profile_id):
            return db["employer_profiles"].get(employer_profile_id)

        def emp_find_by_user_id(user_id):
            return next(
                (e for e in db["employer_profiles"].values() if e.user_id == user_id),
                None,
            )

        monkeypatch.setattr(EmployerProfile, "create_pending", staticmethod(employer_create_pending))
        monkeypatch.setattr(EmployerProfile, "find_by_id", staticmethod(emp_find_by_id))
        monkeypatch.setattr(EmployerProfile, "find_by_user_id", staticmethod(emp_find_by_user_id))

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

        def app_recent_for_dashboard(student_profile_id, limit=5):
            items = app_list_by_student(student_profile_id)
            active_count = sum(
                item["current_status"] in ("submitted", "under_review", "shortlisted", "accepted")
                for item in items
            )
            return active_count, items[:limit]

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
        monkeypatch.setattr(
            Application, "recent_for_dashboard",
            staticmethod(app_recent_for_dashboard),
        )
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

        def app_withdraw(application_id, student_profile_id, user_id):
            application = db["applications"].get(application_id)
            if application is None or application.student_profile_id != student_profile_id:
                return False
            student_profile = next(
                (
                    profile for profile in db["profiles"].values()
                    if profile.student_profile_id == student_profile_id
                ),
                None,
            )
            if student_profile is None or student_profile.user_id != user_id:
                return False
            if not Application.is_withdrawable(application.current_status):
                raise ApplicationWithdrawalError(
                    "This application can no longer be withdrawn."
                )
            if any(
                interview.application_id == application_id
                and interview.status == "scheduled"
                for interview in db["interviews"].values()
            ):
                raise ApplicationWithdrawalError(
                    "You cannot withdraw an application after an interview has been scheduled."
                )

            old_status = application.current_status
            application.current_status = "withdrawn"
            hist_add(
                application_id,
                old_status,
                "withdrawn",
                user_id,
                "Application withdrawn by student",
            )
            opportunity = db["opportunities"].get(application.opportunity_id)
            employer = (
                db["employer_profiles"].get(opportunity.employer_profile_id)
                if opportunity else None
            )
            student = db["profiles"].get(student_profile_id)
            student_user = find_by_id(student.user_id) if student else None
            if employer is not None:
                from app.services.notification_service import notify

                notify(
                    employer.user_id,
                    "application_withdrawn",
                    f"{student_user.full_name if student_user else 'A student'} withdrew "
                    f"their application for {opportunity.title}.",
                )
            return True

        monkeypatch.setattr(Application, "change_status", staticmethod(app_change_status))
        monkeypatch.setattr(Application, "withdraw", staticmethod(app_withdraw))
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
        def _opp_bundle(opp):
            emp = EmployerProfile.find_by_id(opp.employer_profile_id)
            return {
                "opportunity": opp,
                "organization": {
                    "employer_profile_id": emp.employer_profile_id if emp else opp.employer_profile_id,
                    "user_id": emp.user_id if emp else None,
                    "organization_name": emp.organization_name if emp else "Employer",
                    "industry": emp.industry if emp else None,
                    "location": emp.location if emp else None,
                },
            }

        def opp_find_by_id(opportunity_id):
            return db["opportunities"].get(opportunity_id)

        def opp_find_public(opportunity_id, **kwargs):
            opp = db["opportunities"].get(opportunity_id)
            if opp is None or opp.status in ("draft", "archived", "hidden"):
                return None
            return _opp_bundle(opp)

        def opp_list_published(**kwargs):
            return [
                _opp_bundle(opp)
                for opp in db["opportunities"].values()
                if opp.is_open()
            ]

        def opp_search(q="", opp_type="", location="", skill="", deadline="",
                       sort="newest", employer="", limit=10, page=1, **kwargs):
            results = []
            q_lower = (q or "").strip().lower()
            loc_lower = (location or "").strip().lower()
            skill_lower = (skill or "").strip().lower()
            emp_lower = (employer or "").strip().lower()
            for opp in db["opportunities"].values():
                if not opp.is_open():
                    continue
                bundle = _opp_bundle(opp)
                org_name = (bundle["organization"].get("organization_name") or "").lower()
                if q_lower and (
                    q_lower not in (opp.title or "").lower()
                    and q_lower not in (opp.required_skills or "").lower()
                    and q_lower not in org_name
                ):
                    continue
                if opp_type and opp.type != opp_type:
                    continue
                if loc_lower:
                    if loc_lower == "remote" and opp.remote_status != "remote":
                        continue
                    if loc_lower != "remote" and loc_lower not in (opp.location or "").lower():
                        continue
                if skill_lower and skill_lower not in (opp.required_skills or "").lower():
                    continue
                if emp_lower and emp_lower not in org_name:
                    continue
                results.append(bundle)
            return results[:limit]

        monkeypatch.setattr(Opportunity, "find_by_id", staticmethod(opp_find_by_id))
        monkeypatch.setattr(Opportunity, "find_public", staticmethod(opp_find_public))
        monkeypatch.setattr(Opportunity, "list_published", staticmethod(opp_list_published))
        monkeypatch.setattr(Opportunity, "search", staticmethod(opp_search))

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

        def notif_create(user_id, notification_type, message, *, db=None, commit=True):
            nid = len(db_state["notifications"]) + 1
            db_state["notifications"][nid] = Notification(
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

        def report_create(reporter_user_id, opportunity_id, reason, description=None,
                          *, db=None, commit=True):
            rid = len(db_state["reports"]) + 1
            db_state["reports"][rid] = Report(
                report_id=rid,
                reporter_user_id=reporter_user_id,
                opportunity_id=opportunity_id,
                reason=reason,
                description=description or None,
                status="open",
                created_at=datetime(2026, 12, 2, 9, 0, rid % 60),
                resolved_at=None,
            )
            return rid

        def report_find_by_id(report_id):
            return db_state["reports"].get(report_id)

        def report_has_open(reporter_user_id, opportunity_id):
            return any(
                r.reporter_user_id == reporter_user_id
                and r.opportunity_id == opportunity_id
                and r.status == "open"
                for r in db_state["reports"].values()
            )

        def report_list_open():
            rows = []
            open_items = [r for r in db_state["reports"].values() if r.status == "open"]
            open_items.sort(key=lambda r: (r.created_at or datetime.min, r.report_id), reverse=True)
            for rep in open_items:
                opp = Opportunity.find_by_id(rep.opportunity_id)
                emp = EmployerProfile.find_by_id(opp.employer_profile_id) if opp else None
                reporter = find_by_id(rep.reporter_user_id)
                rows.append({
                    "report": rep,
                    "opportunity_title": opp.title if opp else "Listing",
                    "opportunity_status": opp.status if opp else "published",
                    "employer_name": emp.organization_name if emp else "Employer",
                    "employer_user_id": emp.user_id if emp else None,
                    "reporter_name": reporter.full_name if reporter else "User",
                    "reporter_email": reporter.email if reporter else "",
                })
            return rows

        def report_find_detail(report_id):
            rep = db_state["reports"].get(report_id)
            if rep is None:
                return None
            opp = Opportunity.find_by_id(rep.opportunity_id)
            if opp is None:
                return None
            emp = EmployerProfile.find_by_id(opp.employer_profile_id)
            reporter = find_by_id(rep.reporter_user_id)
            return {
                "report": rep,
                "opportunity": opp,
                "organization": {
                    "employer_profile_id": emp.employer_profile_id if emp else opp.employer_profile_id,
                    "user_id": emp.user_id if emp else None,
                    "organization_name": emp.organization_name if emp else "Employer",
                    "industry": emp.industry if emp else None,
                    "location": emp.location if emp else None,
                },
                "reporter": {
                    "user_id": rep.reporter_user_id,
                    "full_name": reporter.full_name if reporter else "User",
                    "email": reporter.email if reporter else "",
                },
            }

        def report_resolve(report_id, status, *, db=None, commit=True):
            rep = db_state["reports"].get(report_id)
            if rep is None or rep.status != "open":
                return 0
            rep.status = status
            rep.resolved_at = datetime(2026, 12, 3, 12, 0)
            return 1

        def report_resolve_open_for_opp(opportunity_id, status="actioned",
                                        *, exclude_report_id=None, db=None, commit=True):
            count = 0
            for rep in db_state["reports"].values():
                if (rep.opportunity_id == opportunity_id
                        and rep.status == "open"
                        and rep.report_id != exclude_report_id):
                    rep.status = status
                    rep.resolved_at = datetime(2026, 12, 3, 12, 0)
                    count += 1
            return count

        def mod_record(admin_id, action_type, target_user_id=None, opportunity_id=None,
                       report_id=None, action_note=None, *, db=None, commit=True):
            aid = len(db_state["moderation_actions"]) + 1
            db_state["moderation_actions"].append({
                "action_id": aid,
                "admin_id": admin_id,
                "action_type": action_type,
                "target_user_id": target_user_id,
                "opportunity_id": opportunity_id,
                "report_id": report_id,
                "action_note": (action_note or "").strip()[:255] or None,
                "created_at": datetime(2026, 12, 3, 12, 0),
            })
            return aid

        def mod_list_recent(action_types, limit=10):
            items = []
            for a in reversed(db_state["moderation_actions"]):
                if a["action_type"] not in action_types:
                    continue
                admin = find_by_id(a["admin_id"])
                target = find_by_id(a["target_user_id"]) if a["target_user_id"] else None
                opp = Opportunity.find_by_id(a["opportunity_id"]) if a["opportunity_id"] else None
                items.append({
                    **a,
                    "admin_name": admin.full_name if admin else "Admin",
                    "target_name": target.full_name if target else None,
                    "target_email": target.email if target else None,
                    "opportunity_title": opp.title if opp else None,
                })
                if len(items) >= limit:
                    break
            return items

        class _FakeTx:
            def __init__(self):
                self._rep_snap = {
                    rid: (r.status, r.resolved_at) for rid, r in db_state["reports"].items()
                }
                self._notif_len = len(db_state["notifications"])
                self._mod_len = len(db_state["moderation_actions"])
                self._opp_snap = {}
                for r in db_state["reports"].values():
                    opp = Opportunity.find_by_id(r.opportunity_id)
                    if opp is not None:
                        self._opp_snap[opp] = opp.status
                self.committed = False
                self.rolled_back = False

            def commit(self):
                self.committed = True

            def rollback(self):
                self.rolled_back = True
                for rid, (st, res_at) in self._rep_snap.items():
                    if rid in db_state["reports"]:
                        db_state["reports"][rid].status = st
                        db_state["reports"][rid].resolved_at = res_at
                while len(db_state["notifications"]) > self._notif_len:
                    last_key = max(db_state["notifications"].keys())
                    del db_state["notifications"][last_key]
                del db_state["moderation_actions"][self._mod_len:]
                for opp, st in self._opp_snap.items():
                    opp.status = st

        monkeypatch.setattr(Report, "create", staticmethod(report_create))
        monkeypatch.setattr(Report, "find_by_id", staticmethod(report_find_by_id))
        monkeypatch.setattr(Report, "has_open_report", staticmethod(report_has_open))
        monkeypatch.setattr(Report, "list_open", staticmethod(report_list_open))
        monkeypatch.setattr(Report, "find_detail", staticmethod(report_find_detail))
        monkeypatch.setattr(Report, "resolve", staticmethod(report_resolve))
        monkeypatch.setattr(Report, "resolve_open_for_opportunity",
                            staticmethod(report_resolve_open_for_opp))
        monkeypatch.setattr(ModerationAction, "record", staticmethod(mod_record))
        monkeypatch.setattr(ModerationAction, "list_recent", staticmethod(mod_list_recent))
        # The service no longer calls get_db(); give its repositories a fake
        # connection provider instead so commit/rollback can still be asserted.
        monkeypatch.setattr(
            BaseRepository, "_default_connection", staticmethod(lambda: _FakeTx())
        )

        yield db_state


def make_app(upload_folder=None):
    app = create_app("testing")
    if upload_folder:
        app.config["UPLOAD_FOLDER"] = upload_folder
    return app


@pytest.fixture
def app(fake_db):
    return make_app(fake_db["upload_dir"])


@pytest.fixture
def client(app):
    return app.test_client()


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


def register_and_login(client, full_name="Sara Ali", email="sara@example.com",
                       role="student", password=TEST_PASSWORD,
                       organization_name="Brightworks"):
    payload = register_data(
        full_name=full_name, email=email, role=role, password=password
    )
    if role == "employer":
        payload["organization_name"] = organization_name
    client.post("/register", data=payload)
    sign_in(client, email, password)
    return client


def seed_employer_profile(fake_db, user_id, organization_name="Brightworks",
                          verification_status="approved", **overrides):
    existing = next(
        (e for e in fake_db["employer_profiles"].values() if e.user_id == user_id),
        None,
    )
    if existing is not None:
        existing.organization_name = organization_name
        existing.verification_status = verification_status
        for key, value in overrides.items():
            setattr(existing, key, value)
        return existing

    eid = max(fake_db["employer_profiles"], default=0) + 1
    emp = EmployerProfile(
        employer_profile_id=eid,
        user_id=user_id,
        organization_name=organization_name,
        verification_status=verification_status,
        **overrides,
    )
    fake_db["employer_profiles"][eid] = emp
    return emp


def seed_opportunity(fake_db, employer_profile_id, title="Software Engineering Intern",
                     required_skills="Python, SQL", status="published",
                     deadline=None, **overrides):
    oid = max(fake_db["opportunities"], default=0) + 1
    opp = Opportunity(
        opportunity_id=oid,
        employer_profile_id=employer_profile_id,
        title=title,
        description=overrides.pop("description", "Build product features with mentors."),
        type=overrides.pop("type", "internship"),
        location=overrides.pop("location", "Cairo, Egypt"),
        remote_status=overrides.pop("remote_status", "hybrid"),
        eligibility=overrides.pop("eligibility", "3rd- or 4th-year CS students."),
        required_skills=required_skills,
        application_instructions=overrides.pop("application_instructions", "Apply via ICP."),
        deadline=deadline or (date.today() + timedelta(days=30)),
        status=status,
        published_at=overrides.pop("published_at", datetime.now() if status == "published" else None),
        **overrides,
    )
    fake_db["opportunities"][oid] = opp
    return opp


def set_student_profile_fields(fake_db, user_id, **fields):
    profile = fake_db["profiles"].get(user_id)
    if profile is None:
        StudentProfile.create_empty(user_id)
        profile = fake_db["profiles"][user_id]
    for key, value in fields.items():
        setattr(profile, key, value)
    return profile


@pytest.fixture
def employer_client(app, fake_db):
    test_client = app.test_client()
    register_and_login(
        test_client,
        full_name="HR Manager",
        email="hr@brightworks.com",
        role="employer",
        organization_name="Brightworks",
    )
    emp_user = fake_db["users"]["hr@brightworks.com"]
    seed_employer_profile(
        fake_db, emp_user.user_id, organization_name="Brightworks", verification_status="approved"
    )
    return test_client


@pytest.fixture
def admin_client(app, fake_db):
    test_client = app.test_client()
    admin_id = User.register("Portal Admin", "admin@icp.edu", TEST_PASSWORD, "admin")
    sign_in(test_client, "admin@icp.edu", TEST_PASSWORD)
    assert admin_id > 0
    return test_client
