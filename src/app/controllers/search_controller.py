from datetime import date
from flask import Blueprint, abort, render_template, request
from app.db import get_db

search_bp = Blueprint("search", __name__)

SORT_MAP = {
    "newest": "o.published_at DESC, o.opportunity_id DESC",
    "oldest": "o.published_at ASC, o.opportunity_id ASC",
    "deadline": "o.deadline ASC",
}


@search_bp.route("/opportunities")
def index():
    q = request.args.get("q", "").strip()
    opp_type = request.args.get("type", "").strip()
    location = request.args.get("location", "").strip()
    skill = request.args.get("skill", "").strip()
    deadline = request.args.get("deadline", "").strip()
    sort = request.args.get("sort", "newest")

    db = get_db()
    sql = """
        SELECT o.*, e.organization_name
        FROM opportunities o
        JOIN employer_profiles e ON o.employer_profile_id = e.employer_profile_id
        WHERE o.status = 'published' AND o.deadline >= ?
    """
    params = [date.today().isoformat()]

    if q:
        sql += " AND (o.title LIKE ? OR o.required_skills LIKE ? OR e.organization_name LIKE ?)"
        like = f"%{q}%"
        params.extend([like, like, like])
    if opp_type:
        sql += " AND o.type = ?"
        params.append(opp_type)
    if location:
        sql += " AND (o.location LIKE ? OR (? = 'Remote' AND o.is_remote = 1))"
        params.extend([f"%{location}%", location])
    if skill:
        sql += " AND o.required_skills LIKE ?"
        params.append(f"%{skill}%")
    if deadline:
        sql += " AND o.deadline <= ?"
        params.append(deadline)

    sql += f" ORDER BY {SORT_MAP.get(sort, SORT_MAP['newest'])}"
    opportunities = db.execute(sql, params).fetchall()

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
    db = get_db()
    opp = db.execute(
        """
        SELECT o.*, e.organization_name
        FROM opportunities o
        JOIN employer_profiles e ON o.employer_profile_id = e.employer_profile_id
        WHERE o.opportunity_id = ? AND o.status IN ('published', 'closed')
        """,
        (opp_id,),
    ).fetchone()
    if not opp:
        abort(404)
    is_closed = opp["status"] == "closed"
    return render_template("opportunities/detail.html", opp=opp, is_closed=is_closed)