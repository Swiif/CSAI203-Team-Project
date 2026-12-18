"""QuizApp package: the Application Factory lives here.

create_app(config_name) builds a new, fully configured Flask app every time it
is called. Nothing is created at import time, so tests can build as many apps
as they need, each with its own configuration and its own database.
"""
import os
import tempfile

from flask import Flask, jsonify, render_template, request

from config import DEV_SECRET_KEY, config_by_name
from quizapp.models.database import DatabaseManager


def create_app(config_name: str = "development", overrides: dict | None = None) -> Flask:
    """Application Factory: build and return a configured Flask app.

    config_name: "development", "testing" or "production".
    overrides:   optional settings applied last (tests use it for DATABASE_PATH).
    """
    if config_name not in config_by_name:
        valid = ", ".join(sorted(config_by_name))
        raise ValueError(f"Unknown config '{config_name}'. Use one of: {valid}.")

    app = Flask(
        __name__,
        template_folder="views/templates",
        static_folder="views/static",
    )
    app.config.from_object(config_by_name[config_name])
    app.config["CONFIG_NAME"] = config_name
    if overrides:
        app.config.update(overrides)

    if app.config["TESTING"] and not app.config.get("DATABASE_PATH"):
        fd, path = tempfile.mkstemp(prefix="quizapp-test-", suffix=".db")
        os.close(fd)
        app.config["DATABASE_PATH"] = path

    _check_production_settings(app)
    DatabaseManager.instance().init_app(app)
    _register_blueprints(app)
    _register_error_handlers(app)
    _register_template_helpers(app)
    return app


def _check_production_settings(app: Flask) -> None:
    if app.config["CONFIG_NAME"] == "production" and app.config["SECRET_KEY"] in (None, "", DEV_SECRET_KEY):
        raise RuntimeError("Set the SECRET_KEY environment variable before running in production.")


def _register_blueprints(app: Flask) -> None:
    """Each domain of the system is its own Blueprint sub-package."""
    from quizapp.controllers.access import bp as access_bp
    from quizapp.controllers.admin import bp as admin_bp
    from quizapp.controllers.auth import bp as auth_bp
    from quizapp.controllers.questions import bp as questions_bp
    from quizapp.controllers.results import bp as results_bp
    from quizapp.controllers.quizzes import bp as quizzes_bp
    from quizapp.controllers.submissions import bp as submissions_bp

    for blueprint in (auth_bp, admin_bp, questions_bp, results_bp, quizzes_bp, submissions_bp, access_bp):
        app.register_blueprint(blueprint)


def _register_error_handlers(app: Flask) -> None:
    @app.errorhandler(403)
    def forbidden(_error):
        if request.path.startswith("/api/"):
            return jsonify({"message": "You do not have permission to do that."}), 403
        return render_template("errors/403.html"), 403

    @app.errorhandler(404)
    def not_found(_error):
        if request.path.startswith("/api/"):
            return jsonify({"message": "Not found."}), 404
        return render_template("errors/404.html"), 404


def _register_template_helpers(app: Flask) -> None:
    @app.context_processor
    def helpers():
        # Lets the nav bar show a link only once the Blueprint that serves it exists.
        return {"has_endpoint": lambda name: name in app.view_functions}
