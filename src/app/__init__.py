import pymysql
from flask import Flask, render_template, session

from .config import Config
from .db import close_db
from .models.notification import Notification
from .services.auth_service import check_csrf, csrf_token, load_current_user
from .utils import constants as validation_constants
from .utils.validators import graduation_year_range


def create_app(config_class=Config):
    app = Flask(__name__, template_folder="views")
    app.config.from_object(config_class)
    app.teardown_appcontext(close_db)

    from .controllers.main_controller import main_bp
    from .controllers.auth_controller import auth_bp
    from .controllers.student_profile_controller import student_bp
    from .controllers.employer_profile_controller import employer_profile_bp
    from .controllers.opportunity_controller import opportunity_bp
    from .controllers.cv_controller import cv_bp
    from .controllers.application_controller import application_bp
    from .controllers.search_controller import search_bp
    from .controllers.saved_opportunity_controller import saved_opportunity_bp
    from .controllers.applicant_review_controller import applicant_review_bp
    from .controllers.interview_controller import interview_bp
    from .controllers.notification_controller import notification_bp
    from .controllers.employer_approval_controller import employer_approval_bp
    from .controllers.account_admin_controller import account_admin_bp
    from .controllers.report_controller import report_bp
    from .controllers.moderation_controller import moderation_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(student_bp)
    app.register_blueprint(employer_profile_bp)
    app.register_blueprint(opportunity_bp)
    app.register_blueprint(cv_bp)
    app.register_blueprint(application_bp)
    app.register_blueprint(search_bp)
    app.register_blueprint(saved_opportunity_bp)
    app.register_blueprint(applicant_review_bp)
    app.register_blueprint(interview_bp)
    app.register_blueprint(notification_bp)
    app.register_blueprint(employer_approval_bp)
    app.register_blueprint(account_admin_bp)
    app.register_blueprint(report_bp)
    app.register_blueprint(moderation_bp)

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
                return Notification.unread_count(user_id)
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
