from datetime import date
from flask import Blueprint, render_template, request
from app.db import get_db

search_bp = Blueprint("search", __name__)


@search_bp.route("/opportunities")
def index():
    q = request.args.get("q", "").strip()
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
    sql += " ORDER BY o.published_at DESC, o.opportunity_id DESC"
    opportunities = db.execute(sql, params).fetchall()
    return render_template("opportunities/index.html", opportunities=opportunities, q=q)