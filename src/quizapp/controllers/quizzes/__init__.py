from flask import Blueprint

bp = Blueprint("quizzes", __name__)

from quizapp.controllers.quizzes import routes  # noqa: E402,F401  (registers the routes on bp)
