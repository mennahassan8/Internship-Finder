from datetime import datetime

from ..db import get_db
from .opportunity import REMOTE_LABELS, TYPE_LABELS


class DuplicateSavedOpportunityError(Exception):
    """Raised when a student attempts to save the same opportunity twice."""


def _format_dt(value):
    if not value:
        return "Recently"
    if isinstance(value, datetime):
        return value.strftime("%d %b %Y")
    return str(value)


class SavedOpportunity:
    def __init__(self, saved_opportunity_id, student_profile_id, opportunity_id,
                 saved_at=None):
        self.saved_opportunity_id = saved_opportunity_id
        self.student_profile_id = student_profile_id
        self.opportunity_id = opportunity_id
        self.saved_at = saved_at

    def saved_display(self):
        return _format_dt(self.saved_at)

    @staticmethod
    def validate_save(opportunity, student_profile_id):
        """Enforce FR-17 business rules before saving an opportunity."""
        if opportunity is None or opportunity.status in ("draft", "archived", "hidden"):
            return "This opportunity is not available to save."

        if opportunity.status == "closed":
            return "This opportunity is closed and cannot be saved."

        if not opportunity.is_open():
            return "The application deadline for this opportunity has passed, so it cannot be saved."

        from ..repositories.saved_opportunity_repository import SavedOpportunityRepository

        if SavedOpportunityRepository.exists(student_profile_id, opportunity.opportunity_id):
            return "This opportunity is already saved."

        return None

    @staticmethod
    def format_saved_item(saved_opportunity_id, opportunity_id, saved_at, opp,
                          organization_name=None):
        """Build a normalized view-model dictionary for a saved opportunity entry."""
        is_available = bool(opp is not None and opp.is_open())
        can_view_details = bool(
            opp is not None and opp.status not in ("draft", "archived", "hidden")
        )

        if is_available:
            availability_label = "Published"
            availability_reason = ""
        elif opp is not None and opp.status == "closed":
            availability_label = "Unavailable"
            availability_reason = "Closed by employer."
        elif opp is not None and opp.status == "published":
            availability_label = "Unavailable"
            availability_reason = "Application deadline has passed."
        else:
            availability_label = "Unavailable"
            availability_reason = "This opportunity is no longer available."

        return {
            "saved_opportunity_id": saved_opportunity_id,
            "opportunity_id": opportunity_id,
            "saved_at": saved_at,
            "saved_display": _format_dt(saved_at),
            "opportunity": opp,
            "title": opp.title if opp is not None else "Unavailable opportunity",
            "organization_name": organization_name or "Employer",
            "type_label": TYPE_LABELS.get(opp.type, opp.type or "Opportunity") if opp is not None else "Opportunity",
            "remote_label": REMOTE_LABELS.get(opp.remote_status, "") if opp is not None else "",
            "location": (opp.location or "") if opp is not None else "",
            "required_skills": (opp.required_skills or "") if opp is not None else "",
            "deadline_display": opp.deadline_display() if opp is not None else "",
            "opportunity_status": opp.status if opp is not None else "unavailable",
            "is_available": is_available,
            "can_view_details": can_view_details,
            "availability_label": availability_label,
            "availability_reason": availability_reason,
        }

    # Thin compatibility wrappers delegating SQL work to SavedOpportunityRepository.
    @staticmethod
    def exists(student_profile_id, opportunity_id):
        from ..repositories.saved_opportunity_repository import SavedOpportunityRepository

        return SavedOpportunityRepository.exists(student_profile_id, opportunity_id, db=get_db())

    @staticmethod
    def find_by_id(saved_opportunity_id):
        from ..repositories.saved_opportunity_repository import SavedOpportunityRepository

        return SavedOpportunityRepository.find_by_id(saved_opportunity_id, db=get_db())

    @staticmethod
    def find_by_student_and_opportunity(student_profile_id, opportunity_id):
        from ..repositories.saved_opportunity_repository import SavedOpportunityRepository

        return SavedOpportunityRepository.find_by_student_and_opportunity(
            student_profile_id, opportunity_id, db=get_db()
        )

    @staticmethod
    def save(student_profile_id, opportunity_id):
        from ..repositories.saved_opportunity_repository import SavedOpportunityRepository

        return SavedOpportunityRepository.save(student_profile_id, opportunity_id, db=get_db())

    @staticmethod
    def remove(saved_opportunity_id, student_profile_id):
        from ..repositories.saved_opportunity_repository import SavedOpportunityRepository

        return SavedOpportunityRepository.remove(saved_opportunity_id, student_profile_id, db=get_db())

    @staticmethod
    def saved_opportunity_ids(student_profile_id):
        from ..repositories.saved_opportunity_repository import SavedOpportunityRepository

        return SavedOpportunityRepository.saved_opportunity_ids(student_profile_id, db=get_db())

    @staticmethod
    def saved_map(student_profile_id):
        from ..repositories.saved_opportunity_repository import SavedOpportunityRepository

        return SavedOpportunityRepository.saved_map(student_profile_id, db=get_db())

    @staticmethod
    def list_by_student(student_profile_id):
        from ..repositories.saved_opportunity_repository import SavedOpportunityRepository

        return SavedOpportunityRepository.list_by_student(student_profile_id, db=get_db())
