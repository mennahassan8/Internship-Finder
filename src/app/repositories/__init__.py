"""Repository package for encapsulating database queries."""

from .opportunity_search_repository import OpportunitySearchRepository
from .saved_opportunity_repository import SavedOpportunityRepository

__all__ = [
    "OpportunitySearchRepository",
    "SavedOpportunityRepository",
]
