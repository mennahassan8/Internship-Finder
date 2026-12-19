from flask import Blueprint, render_template, request

from ...models.moderation_action import ACTION_LABELS
from ...repositories.moderation_action_repository import ModerationActionRepository
from ...services.auth_service import role_required
from ...services.moderation_history_service import PER_PAGE, clean_history_filters, page_count

moderation_history_bp = Blueprint("moderation_history", __name__,
                                  url_prefix="/admin/moderation-history")


@moderation_history_bp.route("", methods=["GET"])
@role_required("admin")
def history():
    filters, page, errors = clean_history_filters(request.args)
    repo = ModerationActionRepository()
    total = repo.count_history(**filters)
    pages = page_count(total)
    page = min(page, pages)
    actions = repo.search_history(page=page, per_page=PER_PAGE, **filters)
    form = {key: (request.args.get(key) or "").strip() for key in ("action", "admin", "from", "to", "q")}
    for key in errors:
        form[key] = ""
    args_without_page = {key: value for key, value in form.items() if value}
    return render_template(
        "admin/moderation_history.html",
        actions=actions,
        total=total,
        page=page,
        pages=pages,
        labels=ACTION_LABELS,
        admins=repo.list_acting_admins(),
        form=form,
        errors=errors,
        page_args=args_without_page,
    ), 400 if errors else 200
