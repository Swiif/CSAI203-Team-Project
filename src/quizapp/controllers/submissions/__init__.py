from flask import Blueprint

bp = Blueprint("submissions", __name__)

from quizapp.controllers.submissions import routes  # noqa: E402,F401  (registers the routes on bp)
