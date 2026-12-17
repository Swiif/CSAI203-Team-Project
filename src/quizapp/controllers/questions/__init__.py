from flask import Blueprint

bp = Blueprint("questions", __name__)

from quizapp.controllers.questions import routes  # noqa: E402,F401  (registers the routes on bp)
