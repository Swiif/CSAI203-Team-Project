from flask import abort, g, render_template

from quizapp.controllers.decorators import role_required
from quizapp.controllers.results import bp
from quizapp.models import results_model as rm


@bp.get("/gradebook")
@role_required("student")
def gradebook():
    """FR17: the signed-in student's submitted quizzes."""
    return render_template("results/gradebook.html", attempts=rm.student_gradebook(g.user["id"]))


@bp.get("/results/<int:attempt_id>")
@role_required("student")
def view(attempt_id):
    """FR16: one submitted attempt of the signed-in student."""
    result = rm.get_result(attempt_id, g.user["id"])
    if result is None:
        abort(404)
    return render_template("results/result.html", result=result)