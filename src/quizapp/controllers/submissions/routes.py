"""HTTP layer of the submissions module. No SQL here: the rules are in
models/submission_model.py and the SQL is in SubmissionRepository."""
from __future__ import annotations

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    g,
    jsonify,
    redirect,
    render_template,
    request,
    url_for,
)
from werkzeug.wrappers import Response

from quizapp.controllers.access.gate import passcode_required
from quizapp.controllers.decorators import login_required, role_required
from quizapp.models import submission_model as model
from quizapp.models.mailer import send_submission_confirmation

bp = Blueprint("submissions", __name__)


def _has_endpoint(name: str) -> bool:
    return name in current_app.view_functions


def _after_submit_url(attempt_id: int | None) -> str:
    if attempt_id is not None and _has_endpoint("results.view"):
        return url_for("results.view", attempt_id=attempt_id)
    return url_for("submissions.my_quizzes")


# --------------------------------------------------------------------------- #
# FR11: My quizzes
# --------------------------------------------------------------------------- #
@bp.get("/my-quizzes")
@login_required
@role_required("student")
def my_quizzes() -> str:
    student_id = g.user["id"]
    return render_template(
        "submissions/my_quizzes.html",
        open_quizzes=model.list_open_quizzes(student_id),
        submitted=model.list_submitted_attempts(student_id),
        has_results=_has_endpoint("results.view"),
    )


# --------------------------------------------------------------------------- #
# FR9 / FR11 / FR12 / FR15: take a quiz (start or resume)
# --------------------------------------------------------------------------- #
@bp.get("/quizzes/<int:quiz_id>/take")
@login_required
@role_required("student")
@passcode_required
def take_quiz(quiz_id: int) -> str | Response:
    student_id = g.user["id"]
    try:
        attempt = model.start_or_resume_attempt(quiz_id, student_id)
        exam = model.get_exam(attempt["id"], student_id)
    except model.QuizNotFound:
        abort(404)
    except model.AlreadySubmitted as exc:
        flash(exc.message, "info")
        return redirect(_after_submit_url(exc.attempt_id))
    except model.SubmissionError as exc:
        flash(exc.message, "error")
        return redirect(url_for("submissions.my_quizzes"))

    attempt_id = exam["attempt"]["id"]
    js_config = {
        "attempt_id": attempt_id,
        "user_id": student_id,
        "remaining_seconds": exam["remaining_seconds"],
        "saved_answers": exam["saved_answers"],
        "save_url": url_for("submissions.autosave_answer", attempt_id=attempt_id),
        "submit_url": url_for("submissions.submit_quiz", attempt_id=attempt_id),
    }
    return render_template(
        "submissions/take_quiz.html",
        exam=exam,
        js_config=js_config,
        submit_url=js_config["submit_url"],
    )


# --------------------------------------------------------------------------- #
# NFR4: auto-save one answer (JSON)
# --------------------------------------------------------------------------- #
@bp.post("/attempts/<int:attempt_id>/answers")
@login_required
@role_required("student")
def autosave_answer(attempt_id: int):
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify(error="Send a JSON object."), 400
    try:
        saved_at = model.save_answer(
            attempt_id, g.user["id"], payload.get("question_id"), payload.get("answer")
        )
    except model.SubmissionError as exc:
        return jsonify(error=exc.message), exc.status_code
    return jsonify(saved=True, saved_at=saved_at)


# --------------------------------------------------------------------------- #
# FR12 / FR13 / FR15 / FR20: submit (JSON from the page script, or a plain form)
# --------------------------------------------------------------------------- #
@bp.post("/attempts/<int:attempt_id>/submit")
@login_required
@role_required("student")
def submit_quiz(attempt_id: int):
    wants_json = request.is_json
    if wants_json:
        payload = request.get_json(silent=True)
        payload = payload if isinstance(payload, dict) else {}
        answers, auto_submitted = payload.get("answers"), payload.get("auto_submitted") is True
    else:
        answers = {key[2:]: value for key, value in request.form.items() if key.startswith("q_")}
        auto_submitted = request.form.get("auto_submitted") == "1"

    try:
        result = model.submit_attempt(attempt_id, g.user["id"], answers, auto_submitted)
    except model.SubmissionError as exc:
        if wants_json:
            body = {"error": exc.message}
            if isinstance(exc, model.AlreadySubmitted):
                body["redirect"] = _after_submit_url(attempt_id)
            return jsonify(body), exc.status_code
        if isinstance(exc, (model.AttemptNotFound, model.AttemptForbidden)):
            abort(exc.status_code)
        flash(exc.message, "error")
        return redirect(url_for("submissions.my_quizzes"))

    # Best effort: the submission is already saved whatever happens to the email.
    send_submission_confirmation(
        g.user["email"],
        g.user["full_name"] or g.user["username"],
        result["quiz_title"],
        result["score"],
        result["max_score"],
        result["submitted_display"],
    )

    target = _after_submit_url(attempt_id)
    if wants_json:
        return jsonify(ok=True, redirect=target, is_late=result["is_late"])
    flash("Your quiz was submitted.", "success")
    return redirect(target)


# --------------------------------------------------------------------------- #
# FR14: instructor / admin adjusts marks
# --------------------------------------------------------------------------- #
@bp.route("/attempts/<int:attempt_id>/grade", methods=["GET", "POST"])
@login_required
@role_required("instructor", "admin")
def grade_attempt(attempt_id: int):
    entered: dict[str, str] = {}
    status = 200
    if request.method == "POST":
        entered = {key[5:]: value for key, value in request.form.items() if key.startswith("mark_")}
        try:
            total = model.adjust_marks(attempt_id, entered)
        except model.AttemptNotFound:
            abort(404)
        except model.InvalidMarks as exc:
            flash(exc.message, "error")
            status = 400
        else:
            flash(f"Marks saved. New total: {total:g}.", "success")
            return redirect(url_for("submissions.grade_attempt", attempt_id=attempt_id))

    try:
        detail = model.get_attempt_for_grading(attempt_id)
    except model.AttemptNotFound:
        abort(404)
    return render_template("submissions/grade_attempt.html", detail=detail, entered=entered), status


# --------------------------------------------------------------------------- #
# FR24: instructor / admin sets grading policy (standard vs negative)
# --------------------------------------------------------------------------- #
@bp.route("/quizzes/<int:quiz_id>/grading", methods=["GET", "POST"])
@login_required
@role_required("instructor", "admin")
def grading_policy(quiz_id: int):
    quiz = model._get_quiz(quiz_id)
    if quiz is None:
        abort(404)
    if g.user["role"] == "instructor" and quiz["instructor_id"] != g.user["id"]:
        abort(403)

    locked = model.has_submitted_attempts(quiz_id)
    status = 200
    if request.method == "POST":
        policy = request.form.get("policy", "").strip()
        try:
            model.set_quiz_policy(quiz_id, policy)
        except model.QuizNotFound:
            abort(404)
        except model.PolicyLocked as exc:
            flash(exc.message, "error")
            status = 409
        except model.SubmissionError as exc:
            flash(exc.message, "error")
            status = exc.status_code
        else:
            flash("Grading policy saved.", "success")
            return redirect(url_for("submissions.grading_policy", quiz_id=quiz_id))

    current_policy = model.get_quiz_policy(quiz_id)
    return (
        render_template(
            "submissions/grading_policy.html",
            quiz=quiz,
            policy=current_policy,
            locked=locked,
        ),
        status,
    )
