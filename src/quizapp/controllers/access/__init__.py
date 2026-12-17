from flask import Blueprint

bp = Blueprint("access", __name__)

from quizapp.controllers.access import routes  # noqa: E402,F401  (registers the routes on bp)
