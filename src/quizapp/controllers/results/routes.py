from flask import g, render_template

from quizapp.controllers.decorators import role_required
from quizapp.controllers.results import bp
from quizapp.models import results_model as rm


@bp.get("/gradebook")
@role_required("student")
def gradebook():
    """FR17: the signed-in student's submitted quizzes."""
    return render_template("results/gradebook.html", attempts=rm.student_gradebook(g.user["id"]))