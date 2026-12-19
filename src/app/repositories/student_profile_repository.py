from __future__ import annotations

from ..models.student_profile import StudentProfile
from .base_repository import BaseRepository


class StudentProfileRepository(BaseRepository):

    def get_by_id(self, student_profile_id: int) -> StudentProfile | None:
        row = self._fetch_one(
            "SELECT * FROM student_profiles WHERE student_profile_id = %s",
            (student_profile_id,),
        )
        return self._build(StudentProfile, row)

    def get_by_user_id(self, user_id: int) -> StudentProfile | None:
        row = self._fetch_one("SELECT * FROM student_profiles WHERE user_id = %s", (user_id,))
        return self._build(StudentProfile, row)

    def create_empty(self, user_id: int, *, commit: bool = True) -> int:
        result = self._execute(
            "INSERT INTO student_profiles (user_id) VALUES (%s)", (user_id,), commit=commit,
        )
        return int(result.lastrowid)

    def get_or_create(self, user_id: int) -> StudentProfile:
        profile = self.get_by_user_id(user_id)
        if profile is None:
            self.create_empty(user_id)
            profile = self.get_by_user_id(user_id)
        return profile

    def update(self, profile: StudentProfile, *, commit: bool = True) -> int:
        return self._execute(
            "UPDATE student_profiles SET university = %s, program = %s, "
            "graduation_year = %s, skills = %s, interests = %s, experience_summary = %s "
            "WHERE student_profile_id = %s",
            (profile.university, profile.program, profile.graduation_year, profile.skills,
             profile.interests, profile.experience_summary, profile.student_profile_id),
            commit=commit,
        ).rowcount
