from datetime import date, datetime

from ..models.moderation_action import ACTION_LABELS
from ..utils.validators import clean_search_query

PER_PAGE = 20
MAX_PAGE = 10000


def _parse_date(value, label, errors, key):
    text = (value or "").strip()
    if not text:
        return None
    try:
        parsed = datetime.strptime(text, "%Y-%m-%d").date()
    except ValueError:
        errors[key] = f"{label} must be a real date (YYYY-MM-DD)."
        return None
    if parsed > date.today():
        errors[key] = f"{label} cannot be in the future."
        return None
    return parsed


def clean_history_filters(args):
    errors = {}
    filters = {}

    action_type = (args.get("action") or "").strip()
    if action_type:
        if action_type in ACTION_LABELS:
            filters["action_type"] = action_type
        else:
            errors["action"] = "Choose an action type from the list."

    admin = (args.get("admin") or "").strip()
    if admin:
        if admin.isdigit() and int(admin) > 0:
            filters["admin_id"] = int(admin)
        else:
            errors["admin"] = "Choose an administrator from the list."

    date_from = _parse_date(args.get("from"), "Start date", errors, "from")
    date_to = _parse_date(args.get("to"), "End date", errors, "to")
    if date_from and date_to and date_from > date_to:
        errors["to"] = "End date must be on or after the start date."
        date_to = None
    if date_from:
        filters["date_from"] = date_from
    if date_to:
        filters["date_to"] = date_to

    query = clean_search_query(args.get("q", ""))
    if query:
        filters["query"] = query

    page_text = (args.get("page") or "1").strip()
    page = int(page_text) if page_text.isdigit() else 1
    page = min(max(page, 1), MAX_PAGE)
    return filters, page, errors


def page_count(total, per_page=PER_PAGE):
    return max(1, -(-total // per_page))
