from flask import Blueprint, abort, render_template, request, session

from ...models.student_profile import StudentProfile
from ...repositories.opportunity_search_repository import OpportunitySearchRepository
from ...repositories.saved_opportunity_repository import SavedOpportunityRepository

search_bp = Blueprint("search", __name__)


@search_bp.route("/opportunities")
def index():
    q = request.args.get("q", "").strip()
    opp_type = request.args.get("type", "").strip()
    location = request.args.get("location", "").strip()
    skill = request.args.get("skill", "").strip()
    deadline = request.args.get("deadline", "").strip()
    employer = request.args.get("employer", "").strip()
    sort = request.args.get("sort", "newest").strip() or "newest"
    page = request.args.get("page", 1, type=int) or 1

    opportunities = OpportunitySearchRepository.search(
        q=q,
        opp_type=opp_type,
        location=location,
        skill=skill,
        deadline=deadline,
        employer=employer,
        sort=sort,
        limit=10,
        page=page,
    )
    saved_map = {}
    if session.get("role") == "student":
        profile = StudentProfile.get_or_create(session["user_id"])
        saved_map = SavedOpportunityRepository.saved_map(profile.student_profile_id)

    return render_template(
        "opportunities/index.html",
        opportunities=opportunities,
        saved_map=saved_map,
        q=q,
        opp_type=opp_type,
        location=location,
        skill=skill,
        deadline=deadline,
        employer=employer,
        sort=sort,
        page=page,
    )


@search_bp.route("/opportunities/<int:opp_id>")
def detail(opp_id):
    record = OpportunitySearchRepository.find_public(opp_id)
    if not record:
        abort(404)

    opp = record["opportunity"]
    organization = record["organization"]
    is_closed = opp.status != "published" or not opp.is_open()
    saved_item = None
    if session.get("role") == "student":
        profile = StudentProfile.get_or_create(session["user_id"])
        saved_item = SavedOpportunityRepository.find_by_student_and_opportunity(
            profile.student_profile_id, opp_id
        )

    return render_template(
        "opportunities/detail.html",
        opp=opp,
        organization=organization,
        is_closed=is_closed,
        saved_item=saved_item,
    )
