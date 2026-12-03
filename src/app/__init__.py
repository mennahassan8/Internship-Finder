"""Application factory: builds the Flask app and registers the Controllers."""
from flask import Flask, render_template, session

from .config import Config
from .db import close_db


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

    @app.after_request
    def no_cache_for_signed_in_pages(response):
        # FR-03: after logout, the browser's Back button must not show protected pages.
        if session.get("user_id"):
            response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate"
            response.headers["Pragma"] = "no-cache"
        return response

    @app.errorhandler(403)
    def forbidden(_error):
        return render_template("errors/403.html"), 403

    @app.errorhandler(404)
    def not_found(_error):
        return render_template("errors/404.html"), 404

    @app.context_processor
    def nav_links():
        # Lets the navigation bar show links to other members' pages once they exist.
        def has_endpoint(name):
            return name in app.view_functions
        return {"has_endpoint": has_endpoint}

    return app
