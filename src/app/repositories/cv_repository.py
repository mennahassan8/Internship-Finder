"""Persistence operations for student CV metadata and stored files."""

from __future__ import annotations

import os

from ..models.cv import CV
from .base_repository import BaseRepository


class CVRepository(BaseRepository):
    def get_active(self, student_profile_id: int) -> CV | None:
        row = self._fetch_one(
            "SELECT * FROM cvs "
            "WHERE student_profile_id = %s AND is_active = TRUE "
            "ORDER BY uploaded_at DESC, cv_id DESC LIMIT 1",
            (student_profile_id,),
        )
        return self._build(CV, row)

    def get_by_id(self, cv_id: int) -> CV | None:
        row = self._fetch_one(
            "SELECT * FROM cvs WHERE cv_id = %s",
            (cv_id,),
        )
        return self._build(CV, row)

    def store(
        self, student_profile_id: int, file_name: str, file_bytes: bytes,
        upload_root: str,
    ) -> CV:
        """Replace the active CV metadata and write its file as one operation."""
        db = self.db
        written_path = None
        try:
            with db.cursor() as cur:
                cur.execute(
                    "UPDATE cvs SET is_active = FALSE "
                    "WHERE student_profile_id = %s AND is_active = TRUE",
                    (student_profile_id,),
                )
                cur.execute(
                    "INSERT INTO cvs (student_profile_id, file_name, file_type, "
                    "file_size_bytes, storage_reference, is_active) "
                    "VALUES (%s, %s, 'pdf', %s, '', TRUE)",
                    (student_profile_id, file_name, len(file_bytes)),
                )
                cv_id = cur.lastrowid
                storage_reference = f"cv/{student_profile_id}/{cv_id}.pdf"
                cur.execute(
                    "UPDATE cvs SET storage_reference = %s WHERE cv_id = %s",
                    (storage_reference, cv_id),
                )

            target_dir = os.path.join(
                os.path.abspath(upload_root), "cv", str(student_profile_id)
            )
            os.makedirs(target_dir, exist_ok=True)
            written_path = os.path.join(target_dir, f"{cv_id}.pdf")
            with open(written_path, "wb") as file:
                file.write(file_bytes)

            db.commit()
        except Exception:
            db.rollback()
            if written_path and os.path.exists(written_path):
                try:
                    os.remove(written_path)
                except OSError:
                    pass
            raise

        cv = self.get_by_id(cv_id)
        if cv is None:
            raise RuntimeError("Stored CV metadata could not be reloaded.")
        return cv

    def replace(
        self, student_profile_id: int, file_name: str, file_bytes: bytes,
        upload_root: str,
    ) -> CV:
        return self.store(student_profile_id, file_name, file_bytes, upload_root)

    def remove_active(self, student_profile_id: int) -> bool:
        result = self._execute(
            "UPDATE cvs SET is_active = FALSE "
            "WHERE student_profile_id = %s AND is_active = TRUE",
            (student_profile_id,),
        )
        return result.rowcount > 0

    def is_accessible_by_employer(self, cv_id: int, employer_user_id: int) -> bool:
        row = self._fetch_one(
            "SELECT 1 FROM applications a "
            "JOIN opportunities o ON o.opportunity_id = a.opportunity_id "
            "JOIN employer_profiles ep ON ep.employer_profile_id = o.employer_profile_id "
            "WHERE a.cv_id = %s AND ep.user_id = %s LIMIT 1",
            (cv_id, employer_user_id),
        )
        return row is not None
