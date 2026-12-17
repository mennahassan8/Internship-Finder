from ..db import get_db
from ..utils.validators import validate_student_profile

STRENGTH_FIELDS = [
    ("full_name", "Add your full name"),
    ("university", "Add your university"),
    ("program", "Add your study program"),
    ("graduation_year", "Add your graduation year"),
    ("skills", "Add your skills"),
    ("interests", "Add your career interests"),
    ("experience_summary", "Add an experience summary"),
]


class StudentProfile:
    def __init__(self, student_profile_id, user_id, university=None, program=None,
                 graduation_year=None, skills=None, interests=None, experience_summary=None):
        self.student_profile_id = student_profile_id
        self.user_id = user_id
        self.university = university
        self.program = program
        self.graduation_year = graduation_year
        self.skills = skills
        self.interests = interests
        self.experience_summary = experience_summary

    @staticmethod
    def clean(data):
        return validate_student_profile(data)

    @staticmethod
    def validate(data):
        return validate_student_profile(data)[1]

    def strength(self, full_name):
        values = {"full_name": full_name, **self.__dict__}
        missing = [hint for field, hint in STRENGTH_FIELDS if not values.get(field)]
        percent = round(100 * (len(STRENGTH_FIELDS) - len(missing)) / len(STRENGTH_FIELDS))
        return percent, (missing[0] if missing else "Your profile is complete")

    def skills_list(self):
        return [s.strip() for s in (self.skills or "").split(",") if s.strip()]

    @staticmethod
    def get_by_user(user_id):
        db = get_db()
        with db.cursor() as cur:
            cur.execute("SELECT * FROM student_profiles WHERE user_id = %s", (user_id,))
            row = cur.fetchone()
        return StudentProfile(**row) if row else None

    @staticmethod
    def create_empty(user_id):
        db = get_db()
        with db.cursor() as cur:
            cur.execute("INSERT INTO student_profiles (user_id) VALUES (%s)", (user_id,))
            profile_id = cur.lastrowid
        db.commit()
        return profile_id

    @staticmethod
    def get_or_create(user_id):
        profile = StudentProfile.get_by_user(user_id)
        if profile is None:
            StudentProfile.create_empty(user_id)
            profile = StudentProfile.get_by_user(user_id)
        return profile

    def save(self):
        db = get_db()
        with db.cursor() as cur:
            cur.execute(
                "UPDATE student_profiles SET university = %s, program = %s, "
                "graduation_year = %s, skills = %s, interests = %s, experience_summary = %s "
                "WHERE student_profile_id = %s",
                (self.university, self.program, self.graduation_year, self.skills,
                 self.interests, self.experience_summary, self.student_profile_id),
            )
        db.commit()
