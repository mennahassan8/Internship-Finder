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
    def _repo():
        from ..repositories.student_profile_repository import StudentProfileRepository

        return StudentProfileRepository()

    @staticmethod
    def get_by_user(user_id):
        return StudentProfile._repo().get_by_user_id(user_id)

    @staticmethod
    def create_empty(user_id):
        return StudentProfile._repo().create_empty(user_id)

    @staticmethod
    def get_or_create(user_id):
        profile = StudentProfile.get_by_user(user_id)
        if profile is None:
            StudentProfile.create_empty(user_id)
            profile = StudentProfile.get_by_user(user_id)
        return profile

    def save(self):
        StudentProfile._repo().update(self)
