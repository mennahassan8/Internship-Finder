"""StudentProfile Model – table `student_profiles` (Design Document 4.4.3).

One profile per student account (user_id is UNIQUE).
Other modules (CV, Applications) use `student_profile_id` from here.
"""
from datetime import date

from ..db import get_db

# Fields shown on the profile page, in order, with their maximum length.
TEXT_LIMITS = {"university": 100, "program": 100}
REQUIRED_FIELDS = ("full_name", "university", "program", "graduation_year")
# Fields counted for "Profile strength" on the dashboard, with the hint to show if missing.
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

    # ---------- business rules ----------
    @staticmethod
    def validate(data):
        """Check the submitted profile form. Returns {field: error}; empty = valid."""
        errors = {}
        labels = {"full_name": "Full name", "university": "University",
                  "program": "Program", "graduation_year": "Graduation year"}
        for field in REQUIRED_FIELDS:
            if not data.get(field):
                errors[field] = f"{labels[field]} is required."

        if data.get("full_name") and len(data["full_name"]) > 100:
            errors["full_name"] = "Full name must be at most 100 characters."
        for field, limit in TEXT_LIMITS.items():
            if data.get(field) and len(data[field]) > limit:
                errors[field] = f"{labels[field]} must be at most {limit} characters."

        year = data.get("graduation_year")
        if year:
            this_year = date.today().year
            if not year.isdigit() or not (this_year - 60 <= int(year) <= this_year + 10):
                errors["graduation_year"] = (
                    f"Enter a year between {this_year - 60} and {this_year + 10}."
                )
        return errors

    def strength(self, full_name):
        """Return (percent, hint) for the dashboard 'Profile strength' card."""
        values = {"full_name": full_name, **self.__dict__}
        missing = [hint for field, hint in STRENGTH_FIELDS if not values.get(field)]
        percent = round(100 * (len(STRENGTH_FIELDS) - len(missing)) / len(STRENGTH_FIELDS))
        return percent, (missing[0] if missing else "Your profile is complete")

    def skills_list(self):
        return [s.strip() for s in (self.skills or "").split(",") if s.strip()]

    # ---------- persistence ----------
    @staticmethod
    def get_by_user(user_id):
        db = get_db()
        with db.cursor() as cur:
            cur.execute("SELECT * FROM student_profiles WHERE user_id = %s", (user_id,))
            row = cur.fetchone()
        return StudentProfile(**row) if row else None

    @staticmethod
    def create_empty(user_id):
        """Create the (empty) profile for a new student. Returns student_profile_id."""
        db = get_db()
        with db.cursor() as cur:
            cur.execute("INSERT INTO student_profiles (user_id) VALUES (%s)", (user_id,))
            profile_id = cur.lastrowid
        db.commit()
        return profile_id

    @staticmethod
    def get_or_create(user_id):
        """Used by every module that needs the signed-in student's profile."""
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
