"""Storage for employer organization profiles (all SQL for this entity)."""

from __future__ import annotations

from typing import Any

from ..models.employer_profile import VERIFICATION_LABELS, EmployerProfile
from .base_repository import BaseRepository


class EmployerProfileRepository(BaseRepository):
    """Reads and writes employer profiles, returning domain models."""

    def get_by_id(self, employer_profile_id: int) -> EmployerProfile | None:
        row = self._fetch_one(
            "SELECT * FROM employer_profiles WHERE employer_profile_id = %s",
            (employer_profile_id,),
        )
        return self._build(EmployerProfile, row)

    def get_by_user_id(self, user_id: int) -> EmployerProfile | None:
        row = self._fetch_one(
            "SELECT * FROM employer_profiles WHERE user_id = %s", (user_id,)
        )
        return self._build(EmployerProfile, row)

    def create(
        self,
        user_id: int,
        organization_name: str,
        description: str | None = None,
        industry: str | None = None,
        location: str | None = None,
        contact_email: str | None = None,
        contact_phone: str | None = None,
        website: str | None = None,
        organization_size: str | None = None,
        city: str | None = None,
        country: str | None = None,
        organization_type: str | None = None,
        *,
        commit: bool = True,
    ) -> int:
        """Insert a new (pending) profile and return its generated id."""
        result = self._execute(
            "INSERT INTO employer_profiles (user_id, organization_name, description, "
            "industry, location, contact_email, contact_phone, website, "
            "organization_size, city, country, organization_type) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
            (user_id, organization_name, description, industry, location,
             contact_email, contact_phone, website, organization_size,
             city, country, organization_type),
            commit=commit,
        )
        return int(result.lastrowid)

    def list_pending(self) -> list[dict[str, Any]]:
        """Pending profiles with contact details, as small display bundles."""
        rows = self._fetch_all(
            "SELECT ep.*, u.full_name AS contact_name, u.email AS account_email "
            "FROM employer_profiles ep JOIN users u ON u.user_id = ep.user_id "
            "WHERE ep.verification_status = 'pending' "
            "ORDER BY ep.created_at, ep.employer_profile_id"
        )
        return [
            {
                "profile": EmployerProfile(**{
                    key: value for key, value in row.items()
                    if key not in ("contact_name", "account_email")
                }),
                "contact_name": row.get("contact_name"),
                "account_email": row.get("account_email"),
            }
            for row in rows
        ]

    def set_verification(
        self, employer_profile_id: int, status: str, *, commit: bool = True
    ) -> None:
        if status not in VERIFICATION_LABELS:
            raise ValueError(status)
        self._execute(
            "UPDATE employer_profiles SET verification_status = %s "
            "WHERE employer_profile_id = %s",
            (status, employer_profile_id),
            commit=commit,
        )

    def update_by_user_id(
        self,
        user_id: int,
        organization_name: str,
        description: str | None,
        industry: str | None,
        location: str | None,
        contact_email: str | None,
        contact_phone: str | None,
        website: str | None,
        organization_size: str | None,
        city: str | None = None,
        country: str | None = None,
        organization_type: str | None = None,
        *,
        commit: bool = True,
    ) -> None:
        """Edit a profile. Verification status is deliberately never changed here."""
        self._execute(
            "UPDATE employer_profiles SET organization_name = %s, description = %s, "
            "industry = %s, location = %s, contact_email = %s, contact_phone = %s, "
            "website = %s, organization_size = %s, city = %s, country = %s, "
            "organization_type = %s WHERE user_id = %s",
            (organization_name, description, industry, location, contact_email,
             contact_phone, website, organization_size, city, country,
             organization_type, user_id),
            commit=commit,
        )
