"""Repository package for encapsulating database queries."""

from .base_repository import BaseRepository
from .application_repository import ApplicationRepository
from .application_status_history_repository import ApplicationStatusHistoryRepository
from .cv_repository import CVRepository
from .employer_profile_repository import EmployerProfileRepository
from .interview_repository import InterviewRepository
from .notification_repository import NotificationRepository
from .moderation_action_repository import ModerationActionRepository
from .opportunity_repository import OpportunityRepository
from .opportunity_search_repository import OpportunitySearchRepository
from .report_repository import ReportRepository
from .saved_opportunity_repository import SavedOpportunityRepository
from .student_profile_repository import StudentProfileRepository
from .user_repository import UserRepository

__all__ = [
    "BaseRepository",
    "ApplicationRepository",
    "ApplicationStatusHistoryRepository",
    "CVRepository",
    "EmployerProfileRepository",
    "InterviewRepository",
    "NotificationRepository",
    "ModerationActionRepository",
    "OpportunityRepository",
    "OpportunitySearchRepository",
    "ReportRepository",
    "SavedOpportunityRepository",
    "StudentProfileRepository",
    "UserRepository",
]
