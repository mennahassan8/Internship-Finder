from flask import Blueprint, render_template, request, session

from ...models.student_profile import StudentProfile
from ...repositories.application_repository import ApplicationRepository
from ...repositories.opportunity_search_repository import OpportunitySearchRepository
from ...repositories.saved_opportunity_repository import SavedOpportunityRepository
from ...services.auth_service import role_required
from ...services.recommendation_service import (
    STRATEGY_OPTIONS,
    OpportunityRecommender,
    get_recommendation_strategy,
)

recommendation_bp = Blueprint(
    "recommendation", __name__, url_prefix="/student/recommendations"
)


@recommendation_bp.route("", methods=["GET"])
@role_required("student")
def index():
    profile = StudentProfile.get_or_create(session["user_id"])
    requested_strategy = request.args.get("strategy", "skills").strip().lower()
    strategy = get_recommendation_strategy(requested_strategy)

    open_opportunities = OpportunitySearchRepository.list_published()
    applied_ids = ApplicationRepository().applied_opportunity_ids(
        profile.student_profile_id
    )
    saved_map = SavedOpportunityRepository.saved_map(profile.student_profile_id)

    recommender = OpportunityRecommender(strategy)
    recommendations = recommender.recommend(
        profile,
        open_opportunities,
        exclude_ids=applied_ids,
        limit=10,
    )

    has_profile_info = bool(
        (profile.skills or "").strip()
        or (profile.interests or "").strip()
        or (profile.program or "").strip()
    )

    return render_template(
        "student/recommendations.html",
        recommendations=recommendations,
        saved_map=saved_map,
        selected_strategy=strategy.key,
        strategy=strategy,
        strategy_options=STRATEGY_OPTIONS,
        has_profile_info=has_profile_info,
    )
