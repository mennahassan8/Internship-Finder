"""Build the FR-32 employer dashboard statistics.

This module contains the small "business" step between the controller and the
repository: it asks the repository for the two aggregates and combines them into
one structure the template can render. It contains no SQL and no Flask objects.
"""

from __future__ import annotations

from typing import Any

from ..models.application_status_history import STATUS_LABELS
from ..repositories.opportunity_repository import OpportunityRepository


def get_employer_dashboard_stats(
    employer_profile_id: int,
    *,
    repo: OpportunityRepository | None = None,
) -> dict[str, Any]:
    """Return dashboard stats for one employer (their listings only).

    The repository filters by employer_profile_id in SQL, so this function only
    combines the results. ``repo`` can be injected in tests; in production the
    default repository is used.
    """
    repository = repo or OpportunityRepository()

    # One row per listing (including listings with 0 applications).
    per_listing = repository.count_applications_per_listing(employer_profile_id)

    # A count for every real application status (missing statuses are 0).
    counts_by_status = repository.count_applications_by_status(employer_profile_id)

    # Keep a stable, readable order matching the real Application.STATUSES.
    status_rows = [
        {
            "status": status,
            "label": STATUS_LABELS.get(status, status.replace("_", " ").title()),
            "application_count": counts_by_status.get(status, 0),
        }
        for status in counts_by_status
    ]

    total_applications = sum(item["application_count"] for item in per_listing)

    return {
        "per_listing": per_listing,
        "status_rows": status_rows,
        "total_listings": len(per_listing),
        "total_applications": total_applications,
    }
