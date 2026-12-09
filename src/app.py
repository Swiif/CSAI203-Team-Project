import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from flask import Flask
from controllers.auth_controller import auth_bp
from controllers.question_controller import question_bp
from controllers.quiz_controller import quiz_bp
from controllers.submission_controller import submission_bp
from models.db import close_db, init_db


def create_app() -> Flask:
    app = Flask(__name__)
    app.teardown_appcontext(close_db)

    app.register_blueprint(auth_bp)
    app.register_blueprint(question_bp)
    app.register_blueprint(quiz_bp)
    app.register_blueprint(submission_bp)
    return app


app = create_app()

if __name__ == "__main__":
    init_db()
    port = int(os.environ.get("PORT", 5050))
    app.run(host="127.0.0.1", port=port, debug=True)