from datetime import date, datetime, timedelta

from app.models.application import Application
from app.models.opportunity import Opportunity
from app.models.saved_opportunity import SavedOpportunity
from app.models.student_profile import StudentProfile
from app.models.user import User
from app.repositories.opportunity_search_repository import OpportunitySearchRepository
from app.services.recommendation_service import (
    OpportunityRecommender,
    ProfileMatchStrategy,
    SkillMatchStrategy,
    get_recommendation_strategy,
)
from conftest import register_data, sign_in

FUTURE = date.today() + timedelta(days=20)
PAST = date.today() - timedelta(days=2)


def _make_item(opp_id, title, required_skills="Python, SQL", description="Build features",
               status="published", deadline=FUTURE, org_name="Brightworks"):
    opp = Opportunity(
        opportunity_id=opp_id,
        employer_profile_id=1,
        title=title,
        description=description,
        type="internship",
        location="Cairo",
        remote_status="hybrid",
        required_skills=required_skills,
        deadline=deadline,
        status=status,
        published_at=datetime(2026, 12, 1, 10, 0),
    )
    return {"opportunity": opp, "organization": {"organization_name": org_name}}


# ---------- Strategy Pattern Unit Tests (1D) ----------

def test_skill_match_strategy_scores_case_insensitively():
    profile = StudentProfile(1, 1, skills="python, Flask")
    item_full = _make_item(1, "Backend Intern", required_skills="Python, Flask")
    item_half = _make_item(2, "Fullstack Intern", required_skills="Python, React")
    item_none = _make_item(3, "Mobile Intern", required_skills="Swift, Kotlin")

    strategy = SkillMatchStrategy()
    assert strategy.score(profile, item_full) == (100, ["Python", "Flask"])
    assert strategy.score(profile, item_half) == (50, ["Python"])
    assert strategy.score(profile, item_none) == (0, [])


def test_profile_match_strategy_uses_skills_interests_and_program():
    profile = StudentProfile(
        1, 1,
        program="Data Science",
        skills="Python",
        interests="Machine Learning, Cloud",
    )
    item = _make_item(
        1,
        "Data Science & AI Intern",
        required_skills="Python, SQL",
        description="Work on machine learning pipelines and cloud analytics.",
    )

    strategy = ProfileMatchStrategy()
    score, matched = strategy.score(profile, item)
    # 1 matched skill (+20) + Machine Learning (+10) + Cloud (+10) + Data Science (+10) = 50
    assert score == 50
    assert "Python" in matched
    assert "Machine Learning" in matched
    assert "Cloud" in matched
    assert "Data Science" in matched


def test_recommender_filters_sorts_and_switches_strategies():
    profile = StudentProfile(
        1, 1,
        program="Computer Science",
        skills="Python",
        interests="Backend",
    )
    items = [
        _make_item(1, "Python + React Intern", required_skills="Python, React"),
        _make_item(2, "Python Backend Intern", required_skills="Python", description="Backend APIs"),
        _make_item(3, "Closed Python Intern", required_skills="Python", status="closed"),
        _make_item(4, "Expired Python Intern", required_skills="Python", deadline=PAST),
        _make_item(5, "Already Applied Intern", required_skills="Python"),
        _make_item(6, "Backend Trainee", required_skills="Docker", description="Learn backend systems"),
    ]

    recommender = OpportunityRecommender(get_recommendation_strategy("skills"))
    skill_results = recommender.recommend(profile, items, exclude_ids={5})
    assert [r["opportunity"].opportunity_id for r in skill_results] == [2, 1]
    assert skill_results[0]["score"] == 100
    assert skill_results[1]["score"] == 50

    # Switch strategy dynamically at runtime
    recommender.set_strategy(get_recommendation_strategy("profile"))
    profile_results = recommender.recommend(profile, items, exclude_ids={5})
    ids = [r["opportunity"].opportunity_id for r in profile_results]
    assert 6 in ids  # matched via "Backend" interest even without skill overlap
    assert ids[0] == 2  # highest combined score


def test_recommender_handles_empty_student_profile():
    empty_profile = StudentProfile(1, 1)
    items = [_make_item(1, "Python Intern", required_skills="Python")]
    recommender = OpportunityRecommender()
    assert recommender.recommend(empty_profile, items) == []


# ---------- Route & Access Control Tests (FR-33) ----------

def test_recommendations_access_control(client, fake_db):
    assert client.get("/student/recommendations").status_code == 302

    client.post(
        "/register",
        data=register_data(email="hr@co.com", role="employer", organization_name="Co"),
    )
    sign_in(client, "hr@co.com")
    assert client.get("/student/recommendations").status_code == 403

    admin = User(99, "Admin", "admin@icp.edu", "unused", "admin", "active")
    fake_db["users"]["admin@icp.edu"] = admin
    with client.session_transaction() as sess:
        sess["user_id"] = admin.user_id
        sess["role"] = "admin"
        sess["full_name"] = admin.full_name
    assert client.get("/student/recommendations").status_code == 403


def test_recommendations_route_renders_ranked_results_and_empty_state(
        student_client, fake_db, monkeypatch):
    # Empty profile -> prompt to update profile
    monkeypatch.setattr(OpportunitySearchRepository, "list_published", staticmethod(lambda **kwargs: []))
    empty_resp = student_client.get("/student/recommendations")
    assert empty_resp.status_code == 200
    assert b"Add your skills to get recommendations" in empty_resp.data

    # Populate student profile
    profile = fake_db["profiles"][1]
    profile.skills = "Python, SQL"
    profile.interests = "Backend"
    profile.program = "Computer Science"

    items = [
        _make_item(1, "Python SQL Intern", required_skills="Python, SQL", org_name="Brightworks"),
        _make_item(2, "Python Flask Intern", required_skills="Python, Flask", org_name="NileTech"),
        _make_item(3, "Applied Role", required_skills="Python, SQL", org_name="AppliedCo"),
        _make_item(4, "Backend Trainee", required_skills="Docker", description="Backend systems", org_name="CloudCo"),
    ]
    monkeypatch.setattr(OpportunitySearchRepository, "list_published", staticmethod(lambda **kwargs: items))
    monkeypatch.setattr(Application, "applied_opportunity_ids", staticmethod(lambda pid: {3}))

    SavedOpportunity.save(profile.student_profile_id, 1)

    resp = student_client.get("/student/recommendations")
    assert resp.status_code == 200
    assert b"Python SQL Intern" in resp.data
    assert b"100% match" in resp.data
    assert b"Python Flask Intern" in resp.data
    assert b"50% match" in resp.data
    assert b"Applied Role" not in resp.data
    assert b"Remove from saved" in resp.data
    assert b"Save opportunity" in resp.data

    # Switch strategy to "profile" via query param
    resp_profile = student_client.get("/student/recommendations?strategy=profile")
    assert resp_profile.status_code == 200
    assert b"Backend Trainee" in resp_profile.data
