import pymysql
from flask import Flask, render_template, session

from .config import get_config
from .db import DatabaseManager
from .repositories.notification_repository import NotificationRepository
from .services.auth_service import check_csrf, csrf_token, load_current_user
from .utils import constants as validation_constants
from .utils.validators import graduation_year_range


def create_app(config_name=None):
    config_class = get_config(config_name)
    config_class.validate()
    app = Flask(__name__, template_folder="views")
    app.config.from_object(config_class)
    app.config["CONFIG_NAME"] = config_class.__name__
    DatabaseManager.instance().init_app(app)

    from .controllers import register_blueprints

    register_blueprints(app)

    app.before_request(check_csrf)
    app.before_request(load_current_user)

    @app.after_request
    def no_cache_for_signed_in_pages(response):
        if session.get("user_id"):
            response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate"
            response.headers["Pragma"] = "no-cache"
        return response

    @app.errorhandler(400)
    def bad_request(_error):
        return render_template("errors/400.html"), 400

    @app.errorhandler(403)
    def forbidden(_error):
        return render_template("errors/403.html"), 403

    @app.errorhandler(404)
    def not_found(_error):
        return render_template("errors/404.html"), 404

    @app.errorhandler(500)
    def server_error(_error):
        return render_template("errors/500.html"), 500

    @app.context_processor
    def template_helpers():
        def has_endpoint(name):
            return name in app.view_functions
        def unread_notifications():
            user_id = session.get("user_id")
            if not user_id:
                return 0
            try:
                return NotificationRepository().unread_count(user_id)
            except pymysql.MySQLError:
                return 0

        return {
            "has_endpoint": has_endpoint,
            "csrf_token": csrf_token,
            "validation": validation_constants,
            "graduation_year_range": graduation_year_range,
            "unread_notifications": unread_notifications,
        }

    return app
