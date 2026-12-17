"""FR9 gate used by the routes that start a quiz.

Put @passcode_required on the route that opens a quiz for a student (its URL
must contain <int:quiz_id>, or an API request may send "quiz_id" in its JSON):

    @bp.get("/quizzes/<int:quiz_id>/take")
    @login_required
    @passcode_required
    def take_quiz(quiz_id): ...

Web requests without access are sent to the passcode page and come back here
afterwards. API requests must send the passcode as JSON "passcode" or the
X-Quiz-Passcode header, and get 403 if it is missing or wrong.
"""
from functools import wraps

from flask import jsonify, redirect, request, session, url_for

from quizapp.controllers.decorators import is_api_request
from quizapp.models.services.quiz_access_service import QuizAccessService

SESSION_KEY = "quiz_access"


def has_quiz_access(quiz_id: int, service: QuizAccessService | None = None) -> bool:
    """True when the quiz has no passcode, or this browser entered the current one."""
    version = (service or QuizAccessService()).passcode_version(quiz_id)
    return version is None or session.get(SESSION_KEY, {}).get(str(quiz_id)) == version


def grant_quiz_access(quiz_id: int, service: QuizAccessService | None = None) -> None:
    version = (service or QuizAccessService()).passcode_version(quiz_id)
    grants = dict(session.get(SESSION_KEY, {}))
    grants[str(quiz_id)] = version  # a new passcode gets a new version, so old grants stop working
    session[SESSION_KEY] = grants


def passcode_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        quiz_id = kwargs.get("quiz_id") or _quiz_id_from_body()
        if quiz_id is None:
            return view(*args, **kwargs)

        service = QuizAccessService()
        if has_quiz_access(quiz_id, service):
            return view(*args, **kwargs)

        if is_api_request():
            data = request.get_json(silent=True) or {}
            attempt = data.get("passcode") or request.headers.get("X-Quiz-Passcode", "")
            if service.check_passcode(quiz_id, attempt):
                return view(*args, **kwargs)
            message = "Incorrect passcode." if attempt else "This quiz needs a passcode."
            return jsonify({"message": message}), 403

        return redirect(url_for("access.enter_passcode", quiz_id=quiz_id, next=request.full_path.rstrip("?")))

    return wrapped


def _quiz_id_from_body():
    data = request.get_json(silent=True) or {}
    value = data.get("quiz_id") or request.form.get("quiz_id")
    try:
        return int(value) if value is not None else None
    except (TypeError, ValueError):
        return None
