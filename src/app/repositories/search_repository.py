"""Instance-based repository for public opportunity search.

``OpportunitySearchRepository`` keeps the original static helpers for legacy
callers. This class gives controllers a repository object with an injectable
connection while delegating the SQL to those helpers.
"""

from __future__ import annotations

from .opportunity_search_repository import OpportunitySearchRepository


class SearchRepository(OpportunitySearchRepository):
    """Repository object wrapping the existing public-search helpers."""

    def __init__(self, db=None) -> None:
        self._db = db

    def _delegate(self, helper, *args, **kwargs):
        db = kwargs.pop("db", None) or self._db
        if db is not None:
            kwargs["db"] = db
        return helper(*args, **kwargs)

    def build_search_query(self, *args, **kwargs):
        return OpportunitySearchRepository.build_search_query(*args, **kwargs)

    def search(self, *args, **kwargs):
        return self._delegate(OpportunitySearchRepository.search, *args, **kwargs)

    def find_public(self, *args, **kwargs):
        return self._delegate(OpportunitySearchRepository.find_public, *args, **kwargs)

    def list_published(self, *args, **kwargs):
        return self._delegate(OpportunitySearchRepository.list_published, *args, **kwargs)
