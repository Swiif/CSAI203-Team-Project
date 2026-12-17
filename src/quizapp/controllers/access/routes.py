"""FR9 Access control (passcode): instructor settings page, student passcode page and JSON API."""
from flask import abort, current_app, flash, g, jsonify, redirect, render_template, request, url_for

from quizapp.controllers.access import bp
from quizapp.controllers.access.gate import grant_quiz_access, has_quiz_access
from quizapp.controllers.decorators import login_required, role_required, safe_next_url
from quizapp.models.services.errors import NotFoundError, ServiceError
from quizapp.models.services.quiz_access_service import QuizAccessService

# Nouran's page that starts a quiz; used as the default place to go after the passcode.
START_QUIZ_ENDPOINT = "submissions.take_quiz"


# ---------------------------------------------------------------- web pages
@bp.route("/quizzes/<int:quiz_id>/passcode", methods=["GET", "POST"])
@role_required("instructor", "admin")
def passcode_settings(quiz_id):
    service = QuizAccessService()
    quiz = _quiz_or_404(service.get_quiz, quiz_id)
    if not service.can_manage(g.user, quiz):
        abort(403)

    if request.method == "POST":
        try:
            outcome = service.set_passcode(g.user, quiz.id, request.form.get("passcode", ""))
        except ServiceError as error:
            flash(str(error), "error")
        else:
            if outcome == "set":
                flash("Passcode saved. Students must enter it before they can start this quiz.", "success")
            else:
                flash("Passcode removed. Students can start this quiz without one.", "success")
        return redirect(url_for("access.passcode_settings", quiz_id=quiz.id))

    return render_template("access/passcode_settings.html", quiz=quiz, has_passcode=service.requires_passcode(quiz.id))


@bp.route("/quizzes/<int:quiz_id>/enter", methods=["GET", "POST"])
@login_required
def enter_passcode(quiz_id):
    service = QuizAccessService()
    quiz = _quiz_or_404(service.quiz_for_student, quiz_id)
    target = safe_next_url(request.args.get("next")) or _start_url(quiz.id)

    if has_quiz_access(quiz.id, service):
        return redirect(target)

    error = None
    if request.method == "POST":
        if service.check_passcode(quiz.id, request.form.get("passcode")):
            grant_quiz_access(quiz.id, service)
            return redirect(target)
        error = "Incorrect passcode. Ask your instructor for the right one."
    return render_template("access/enter_passcode.html", quiz=quiz, error=error)


# ---------------------------------------------------------------- JSON API
@bp.put("/api/quizzes/<int:quiz_id>/passcode")
@role_required("instructor", "admin")
def api_set_passcode(quiz_id):
    data = request.get_json(silent=True) or {}
    try:
        outcome = QuizAccessService().set_passcode(g.user, quiz_id, data.get("passcode", ""))
    except ServiceError as error:
        return jsonify({"message": str(error)}), error.status_code
    return jsonify({"quiz_id": quiz_id, "passcode": outcome})


@bp.post("/api/quizzes/<int:quiz_id>/passcode/verify")
@login_required
def api_verify_passcode(quiz_id):
    service = QuizAccessService()
    try:
        quiz = service.quiz_for_student(quiz_id)
    except NotFoundError as error:
        return jsonify({"message": str(error)}), 404
    data = request.get_json(silent=True) or {}
    if not service.check_passcode(quiz.id, data.get("passcode")):
        return jsonify({"message": "Incorrect passcode."}), 403
    grant_quiz_access(quiz.id, service)
    return jsonify({"quiz_id": quiz.id, "access": "granted"})


# ---------------------------------------------------------------- helpers
def _quiz_or_404(finder, quiz_id):
    try:
        return finder(quiz_id)
    except NotFoundError:
        abort(404)


def _start_url(quiz_id: int) -> str:
    if START_QUIZ_ENDPOINT in current_app.view_functions:
        return url_for(START_QUIZ_ENDPOINT, quiz_id=quiz_id)
    return url_for("auth.dashboard")
