"""Application factory: builds the Flask app and registers the Controllers."""
from flask import Flask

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

    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)

    return app
