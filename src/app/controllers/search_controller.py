from flask import Blueprint, abort, render_template, request

from ..models.opportunity import Opportunity

search_bp = Blueprint("search", __name__)


@search_bp.route("/opportunities")
def index():
    q = request.args.get("q", "").strip()
    opp_type = request.args.get("type", "").strip()
    location = request.args.get("location", "").strip()
    skill = request.args.get("skill", "").strip()
    deadline = request.args.get("deadline", "").strip()
    sort = request.args.get("sort", "newest").strip() or "newest"

    opportunities = Opportunity.search(
        q=q,
        opp_type=opp_type,
        location=location,
        skill=skill,
        deadline=deadline,
        sort=sort,
    )

    return render_template(
        "opportunities/index.html",
        opportunities=opportunities,
        q=q,
        opp_type=opp_type,
        location=location,
        skill=skill,
        deadline=deadline,
        sort=sort,
    )


@search_bp.route("/opportunities/<int:opp_id>")
def detail(opp_id):
    record = Opportunity.find_public(opp_id)
    if not record:
        abort(404)

    opp = record["opportunity"]
    organization = record["organization"]
    is_closed = opp.status != "published" or not opp.is_open()

    return render_template(
        "opportunities/detail.html",
        opp=opp,
        organization=organization,
        is_closed=is_closed,
    )