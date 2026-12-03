"""Application factory: builds the Flask app and registers the Controllers."""
from flask import Flask, render_template, session

from .config import Config
from .db import close_db
from .services.auth_service import check_csrf, csrf_token, load_current_user


def create_app(config_class=Config):
    # Views (Jinja2 templates) live in app/views to make MVC visible.
    app = Flask(__name__, template_folder="views")
    app.config.from_object(config_class)
    app.teardown_appcontext(close_db)

    # Controllers
    from .controllers.main_controller import main_bp
    from .controllers.auth_controller import auth_bp
    from .controllers.student_profile_controller import student_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(student_bp)

    # Security checks before every request: CSRF first, then the signed-in account.
    app.before_request(check_csrf)
    app.before_request(load_current_user)

    @app.after_request
    def no_cache_for_signed_in_pages(response):
        # FR-03: after logout, the browser's Back button must not show protected pages.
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
        # has_endpoint: show links to other members' pages once they exist.
        def has_endpoint(name):
            return name in app.view_functions
        return {"has_endpoint": has_endpoint, "csrf_token": csrf_token}

    return app
