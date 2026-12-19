"""Quizzes Blueprint: build, schedule, publish and review quizzes (FR6-FR8, FR10, FR18, FR19).

Controllers only read the request, call quiz_model and answer with a redirect or
a template. All rules and all SQL live in models/quiz_model.py.
"""
import csv
import io

from flask import Response, abort, flash, g, redirect, render_template, request, url_for

from quizapp.controllers.decorators import role_required
from quizapp.controllers.quizzes import bp
from quizapp.models import quiz_model
from quizapp.models.services.errors import ForbiddenError, NotFoundError, ServiceError, ValidationError

instructor_only = role_required("instructor", "admin")


def _run(call, success_message, target):
    """Run one model call: 404/403 pages for missing/foreign quizzes, a flash for everything else."""
    try:
        call()
    except NotFoundError:
        abort(404)
    except ForbiddenError:
        abort(403)
    except ServiceError as error:
        flash(str(error), "error")
    else:
        if success_message:
            flash(success_message, "success")
    return redirect(target)


def _details_from_form():
    return {
        "title": request.form.get("title", ""),
        "description": request.form.get("description", ""),
        "duration_text": request.form.get("duration_minutes", ""),
        "show_feedback": request.form.get("show_feedback") == "1",
    }


# ---------------------------------------------------------------- FR6 list and create
@bp.get("/quizzes", endpoint="list")
@instructor_only
def list_quizzes():
    status = request.args.get("status", "all")
    if status not in quiz_model.STATUS_FILTERS:
        status = "all"
    return render_template(
        "quizzes/list.html", quizzes=quiz_model.list_quizzes(g.user, status), status=status
    )


@bp.route("/quizzes/new", methods=["GET", "POST"], endpoint="new")
@instructor_only
def new_quiz():
    values = {"title": "", "description": "", "duration_text": "60", "show_feedback": True}
    if request.method == "POST":
        values = _details_from_form()
        try:
            quiz_id = quiz_model.create_quiz(g.user, **values)
        except ServiceError as error:
            flash(str(error), "error")
            return render_template("quizzes/new.html", values=values), 400
        flash("Quiz created as a draft. Add questions and a schedule, then publish it.", "success")
        return redirect(url_for("quizzes.edit", quiz_id=quiz_id))
    return render_template("quizzes/new.html", values=values)


# ---------------------------------------------------------------- edit page (details, FR7, FR8, FR10)
@bp.route("/quizzes/<int:quiz_id>/edit", methods=["GET", "POST"], endpoint="edit")
@instructor_only
def edit_quiz(quiz_id):
    if request.method == "POST":
        return _run(
            lambda: quiz_model.update_quiz(g.user, quiz_id, **_details_from_form()),
            "Quiz details saved.",
            url_for("quizzes.edit", quiz_id=quiz_id),
        )
    try:
        quiz = quiz_model.get_manageable_quiz(g.user, quiz_id)
    except NotFoundError:
        abort(404)
    except ForbiddenError:
        abort(403)
    attempts = quiz_model.count_attempts(quiz_id)
    return render_template(
        "quizzes/edit.html",
        quiz=quiz,
        bank=quiz_model.bank_with_selection(quiz_id),
        attempts=attempts,
        can_edit_questions=not quiz["is_published"] and attempts == 0,
        can_delete=attempts == 0,
        submissions=quiz_model.count_submissions(quiz_id),
    )


@bp.post("/quizzes/<int:quiz_id>/questions", endpoint="save_questions")
@instructor_only
def save_questions(quiz_id):
    def save():
        points = {}
        for raw_id in request.form.getlist("question_ids"):
            try:
                question_id = int(raw_id)
            except ValueError:
                raise ValidationError("One of the selected questions is not valid.") from None
            points[question_id] = request.form.get(f"points_{question_id}", "")
        quiz_model.set_questions(g.user, quiz_id, points)

    return _run(save, "Questions saved. Total points updated.", url_for("quizzes.edit", quiz_id=quiz_id))


@bp.post("/quizzes/<int:quiz_id>/schedule", endpoint="save_schedule")
@instructor_only
def save_schedule(quiz_id):
    return _run(
        lambda: quiz_model.set_schedule(
            g.user, quiz_id, request.form.get("start_time"), request.form.get("end_time")
        ),
        "Schedule saved.",
        url_for("quizzes.edit", quiz_id=quiz_id),
    )


@bp.post("/quizzes/<int:quiz_id>/publish", endpoint="set_published")
@instructor_only
def set_published(quiz_id):
    publish = request.form.get("publish") == "1"
    return _run(
        lambda: quiz_model.set_published(g.user, quiz_id, publish),
        "Quiz published. Students can now see it." if publish else "Quiz unpublished. It is a draft again.",
        url_for("quizzes.edit", quiz_id=quiz_id),
    )


@bp.post("/quizzes/<int:quiz_id>/delete", endpoint="delete")
@instructor_only
def delete_quiz(quiz_id):
    title = {}

    def remove():
        title["name"] = quiz_model.delete_quiz(g.user, quiz_id)

    response = _run(remove, None, url_for("quizzes.list"))
    if "name" in title:
        flash(f"Quiz '{title['name']}' deleted.", "success")
    else:  # refused: stay on the quiz page so the reason is next to the quiz
        response = redirect(url_for("quizzes.edit", quiz_id=quiz_id))
    return response


# ---------------------------------------------------------------- FR18 summary, FR19 CSV
@bp.get("/quizzes/<int:quiz_id>/summary", endpoint="summary")
@instructor_only
def quiz_summary(quiz_id):
    try:
        summary = quiz_model.quiz_summary(g.user, quiz_id, request.args.get("q", ""))
    except NotFoundError:
        abort(404)
    except ForbiddenError:
        abort(403)
    return render_template("quizzes/summary.html", **summary)


@bp.get("/quizzes/<int:quiz_id>/export.csv", endpoint="export_csv")
@instructor_only
def export_csv(quiz_id):
    try:
        rows = quiz_model.export_rows(g.user, quiz_id)
    except NotFoundError:
        abort(404)
    except ForbiddenError:
        abort(403)
    if len(rows) == 1:  # header only
        flash("There are no submissions to export yet.", "info")
        return redirect(url_for("quizzes.summary", quiz_id=quiz_id))
    buffer = io.StringIO()
    csv.writer(buffer).writerows(rows)
    return Response(
        "\ufeff" + buffer.getvalue(),  # BOM so Excel shows Arabic names correctly
        mimetype="text/csv",
        headers={"Content-Disposition": f'attachment; filename="quiz-{quiz_id}-results.csv"'},
    )


@bp.post("/quizzes/<int:quiz_id>/duplicate")
@role_required("instructor", "admin")
def duplicate_quiz(quiz_id: int):
    try:
        new_quiz_id = quiz_model.duplicate_quiz(g.user, quiz_id)
    except NotFoundError:
        abort(404)
    except ForbiddenError:
        abort(403)
    flash("Quiz duplicated as a draft.", "success")
    return redirect(url_for("quizzes.edit", quiz_id=new_quiz_id))
