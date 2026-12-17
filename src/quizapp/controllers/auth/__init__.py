from flask import Blueprint

bp = Blueprint("auth", __name__)

from quizapp.controllers.auth import routes  # noqa: E402,F401  (registers the routes on bp)
