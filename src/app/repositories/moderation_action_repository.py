"""Storage for the moderation audit log."""

from __future__ import annotations

from ..models.moderation_action import ACTION_LABELS, MAX_NOTE_LENGTH, ModerationAction
from .base_repository import BaseRepository


class ModerationActionRepository(BaseRepository):
    """Records admin decisions and lists them as domain objects."""

    def record(
        self,
        admin_id: int,
        action_type: str,
        target_user_id: int | None = None,
        opportunity_id: int | None = None,
        report_id: int | None = None,
        action_note: str | None = None,
        *,
        commit: bool = True,
    ) -> int:
        if action_type not in ACTION_LABELS:
            raise ValueError(action_type)
        note = (action_note or "").strip()[:MAX_NOTE_LENGTH] or None
        result = self._execute(
            "INSERT INTO moderation_actions (admin_id, report_id, opportunity_id, "
            "target_user_id, action_type, action_note) VALUES (%s, %s, %s, %s, %s, %s)",
            (admin_id, report_id, opportunity_id, target_user_id, action_type, note),
            commit=commit,
        )
        return int(result.lastrowid)

    def list_recent(
        self, action_types: tuple[str, ...] | list[str], limit: int = 10
    ) -> list[ModerationAction]:
        if not action_types:
            return []
        # Only the placeholder count is interpolated; values stay parameterized.
        placeholders = ", ".join(["%s"] * len(action_types))
        rows = self._fetch_all(
            "SELECT ma.action_id, ma.action_type, ma.action_note, ma.created_at, "
            "ma.report_id, ma.opportunity_id, ma.target_user_id, "
            "admin.full_name AS admin_name, target.full_name AS target_name, "
            "target.email AS target_email, "
            "opp.title AS opportunity_title "
            "FROM moderation_actions ma "
            "JOIN users admin ON admin.user_id = ma.admin_id "
            "LEFT JOIN users target ON target.user_id = ma.target_user_id "
            "LEFT JOIN opportunities opp ON opp.opportunity_id = ma.opportunity_id "
            f"WHERE ma.action_type IN ({placeholders}) "
            "ORDER BY ma.created_at DESC, ma.action_id DESC LIMIT %s",
            (*action_types, limit),
        )
        return [ModerationAction(**row) for row in rows]
