"""Business rules of the submissions module (FR11-FR15, FR24). All SQL is in SubmissionRepository.

Controllers call these functions and never touch the database. Times are stored
as ISO-8601 text; the server clock (now_utc) alone decides deadlines, never the
browser.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from typing import Any, Mapping

from quizapp.models import grading
from quizapp.models.database import now_utc
from quizapp.models.repositories.submission_repository import SubmissionRepository

# The browser auto-submits at 00:00 but the request needs a moment to arrive.
# Without this allowance almost every auto-submit would be flagged late.
SUBMIT_GRACE_SECONDS = 10

TRUE_FALSE_OPTIONS = ["True", "False"]
VALID_POLICIES = ("standard", "negative")


def _repo() -> SubmissionRepository:
    return SubmissionRepository()


# --------------------------------------------------------------------------- #
# Errors (the controller maps status_code to HTTP)
# --------------------------------------------------------------------------- #
class SubmissionError(Exception):
    status_code = 400

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class QuizNotFound(SubmissionError):
    status_code = 404


class AttemptNotFound(SubmissionError):
    status_code = 404


class AttemptForbidden(SubmissionError):
    status_code = 403


class QuizUnavailable(SubmissionError):
    status_code = 403


class AlreadySubmitted(SubmissionError):
    status_code = 409

    def __init__(self, message: str, attempt_id: int | None = None) -> None:
        super().__init__(message)
        self.attempt_id = attempt_id


class DeadlinePassed(SubmissionError):
    status_code = 409


class InvalidAnswer(SubmissionError):
    status_code = 400


class InvalidMarks(SubmissionError):
    status_code = 400


class PolicyLocked(SubmissionError):
    status_code = 409


# --------------------------------------------------------------------------- #
# Time helpers
# --------------------------------------------------------------------------- #
def _as_dt(value: object) -> datetime | None:
    """Parse a datetime/ISO string; naive values are taken as UTC. Bad input -> None."""
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        parsed = value
    else:
        try:
            parsed = datetime.fromisoformat(str(value).strip())
        except ValueError:
            return None
    return parsed.replace(tzinfo=timezone.utc) if parsed.tzinfo is None else parsed.astimezone(timezone.utc)


def _now() -> datetime:
    current = _as_dt(now_utc())
    assert current is not None  # now_utc() always returns a valid time
    return current


def _iso(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).isoformat(timespec="seconds")


def _display(value: object) -> str:
    moment = _as_dt(value)
    return "" if moment is None else moment.strftime("%Y-%m-%d %H:%M UTC")


def compute_deadline(started_at: object, duration_minutes: object, end_time: object) -> datetime | None:
    """started_at + duration, capped by the quiz end_time. None = no limit."""
    started = _as_dt(started_at)
    ends = _as_dt(end_time)
    deadline = None
    if started is not None and duration_minutes:
        deadline = started + timedelta(minutes=float(duration_minutes))  # type: ignore[arg-type]
    if ends is not None and (deadline is None or ends < deadline):
        deadline = ends
    return deadline


def _past_deadline(now: datetime, deadline: datetime | None) -> bool:
    return deadline is not None and now > deadline + timedelta(seconds=SUBMIT_GRACE_SECONDS)


def _is_late(now: datetime, deadline: datetime | None) -> bool:
    return _past_deadline(now, deadline)


# --------------------------------------------------------------------------- #
# Row loading
# --------------------------------------------------------------------------- #
def _load_json_object(text: object) -> dict[str, Any]:
    try:
        value = json.loads(text) if isinstance(text, str) else {}
    except ValueError:
        return {}
    return value if isinstance(value, dict) else {}


def _get_quiz(quiz_id: int) -> dict[str, Any] | None:
    return _repo().find_quiz(quiz_id)


def get_quiz_policy(quiz_id: int) -> str:
    """Return the quiz grading policy ('standard' or 'negative'). Default: 'standard'."""
    return _repo().find_policy(quiz_id) or "standard"


def has_submitted_attempts(quiz_id: int) -> bool:
    """True if at least one student has already submitted this quiz."""
    return _repo().has_submissions(quiz_id)


def set_quiz_policy(quiz_id: int, policy: str) -> str:
    """Save the grading policy for a quiz unless a student has already submitted."""
    if _get_quiz(quiz_id) is None:
        raise QuizNotFound("Quiz not found.")
    if policy not in VALID_POLICIES:
        raise SubmissionError("Invalid grading policy. Choose 'standard' or 'negative'.")
    if has_submitted_attempts(quiz_id):
        raise PolicyLocked("Cannot change grading policy after a student has submitted.")
    _repo().save_policy(quiz_id, policy)
    return policy


def _get_attempt(attempt_id: int) -> dict[str, Any] | None:
    return _repo().find_attempt(attempt_id)


def _owned_attempt(attempt_id: int, student_id: int) -> dict[str, Any]:
    attempt = _get_attempt(attempt_id)
    if attempt is None:
        raise AttemptNotFound("Attempt not found.")
    if attempt["student_id"] != student_id:
        raise AttemptForbidden("This attempt belongs to another student.")
    return attempt


def _load_questions(quiz_id: int) -> list[dict[str, Any]]:
    """Quiz questions WITH the answer key. Never send these rows to a browser."""
    questions = []
    for row in _repo().questions_of(quiz_id):
        if row["q_type"] == "true_false":
            options = list(TRUE_FALSE_OPTIONS)
        else:
            try:
                parsed = json.loads(row["options_json"] or "[]")
            except ValueError:
                parsed = []
            options = [str(item) for item in parsed] if isinstance(parsed, list) else []
        questions.append(
            {
                "id": row["id"],
                "prompt": row["prompt"],
                "type": row["q_type"],
                "options": options,
                "correct_answer": row["correct_answer"],
                "points": row["points"],
            }
        )
    return questions


def _clean_answers(raw: object, valid_ids: set[str]) -> dict[str, str]:
    """Keep only string answers for questions that belong to the quiz."""
    if not isinstance(raw, Mapping):
        return {}
    return {str(k): v for k, v in raw.items() if str(k) in valid_ids and isinstance(v, str)}


# --------------------------------------------------------------------------- #
# FR11: my quizzes
# --------------------------------------------------------------------------- #
def list_open_quizzes(student_id: int) -> list[dict[str, Any]]:
    """Published quizzes the student can start now, or has started and not submitted."""
    now = _now()
    result = []
    for row in _repo().published_quizzes_for(student_id):
        if row["is_submitted"]:
            continue
        starts, ends = _as_dt(row["start_time"]), _as_dt(row["end_time"])
        window_open = (starts is None or now >= starts) and (ends is None or now <= ends)
        in_progress = row["attempt_id"] is not None
        if window_open or in_progress:
            result.append(
                {
                    "id": row["id"],
                    "title": row["title"],
                    "duration_minutes": row["duration_minutes"],
                    "closes_display": _display(row["end_time"]),
                    "status": "in_progress" if in_progress else "new",
                }
            )
    return result


def list_submitted_attempts(student_id: int) -> list[dict[str, Any]]:
    rows = _repo().submitted_attempts_of(student_id)
    return [{**row, "submitted_display": _display(row["submitted_at"])} for row in rows]


# --------------------------------------------------------------------------- #
# FR11 / FR15: start, resume, answers
# --------------------------------------------------------------------------- #
def start_or_resume_attempt(quiz_id: int, student_id: int) -> dict[str, Any]:
    """Return the student's attempt for this quiz, creating it only the first time."""
    quiz = _get_quiz(quiz_id)
    if quiz is None:
        raise QuizNotFound("Quiz not found.")
    if not quiz["is_published"]:
        raise QuizUnavailable("This quiz is not available.")

    existing = _repo().find_student_attempt(quiz_id, student_id)
    if existing is not None:
        if existing["is_submitted"]:
            raise AlreadySubmitted("You have already submitted this quiz.", existing["id"])
        return existing  # resume: never insert a second row

    now = _now()
    starts, ends = _as_dt(quiz["start_time"]), _as_dt(quiz["end_time"])
    if starts is not None and now < starts:
        raise QuizUnavailable(f"This quiz opens at {_display(starts)}.")
    if ends is not None and now > ends:
        raise QuizUnavailable("This quiz has closed.")
    if not _load_questions(quiz_id):
        raise QuizUnavailable("This quiz has no questions yet.")

    return _repo().start_attempt(quiz_id, student_id, _iso(now))


def get_exam(attempt_id: int, student_id: int) -> dict[str, Any]:
    """Everything the exam page needs. The answer key is stripped out."""
    attempt = _owned_attempt(attempt_id, student_id)
    if attempt["is_submitted"]:
        raise AlreadySubmitted("You have already submitted this quiz.", attempt_id)
    quiz = _get_quiz(attempt["quiz_id"])
    if quiz is None:
        raise QuizNotFound("Quiz not found.")

    deadline = compute_deadline(attempt["started_at"], quiz["duration_minutes"], quiz["end_time"])
    remaining = None if deadline is None else max(0, int((deadline - _now()).total_seconds()))
    public_questions = [
        {key: value for key, value in question.items() if key != "correct_answer"}
        for question in _load_questions(quiz["id"])
    ]
    return {
        "attempt": attempt,
        "quiz": quiz,
        "policy": get_quiz_policy(quiz["id"]),
        "questions": public_questions,
        "saved_answers": _load_json_object(attempt["answers_json"]),
        "remaining_seconds": remaining,
    }


def save_answer(attempt_id: int, student_id: int, question_id: object, answer: object) -> str:
    """Auto-save one answer (NFR4). Rejected after the server-side deadline."""
    attempt = _owned_attempt(attempt_id, student_id)
    if attempt["is_submitted"]:
        raise AlreadySubmitted("This quiz was already submitted.", attempt_id)
    quiz = _get_quiz(attempt["quiz_id"])
    if quiz is None:
        raise QuizNotFound("Quiz not found.")

    now = _now()
    if _past_deadline(now, compute_deadline(attempt["started_at"], quiz["duration_minutes"], quiz["end_time"])):
        raise DeadlinePassed("Time is up: answers can no longer be saved.")

    if isinstance(question_id, bool) or not isinstance(question_id, int):
        raise InvalidAnswer("question_id must be an integer.")
    question = next((q for q in _load_questions(quiz["id"]) if q["id"] == question_id), None)
    if question is None:
        raise InvalidAnswer("This question is not part of the quiz.")
    if not isinstance(answer, str) or answer not in question["options"]:
        raise InvalidAnswer("That is not one of the answer choices.")

    if not _repo().save_answer(attempt_id, question_id, answer):
        raise AlreadySubmitted("This quiz was already submitted.", attempt_id)
    return _iso(now)


# --------------------------------------------------------------------------- #
# FR12 / FR13 / FR15 / FR24: submit and grade in ONE transaction
# --------------------------------------------------------------------------- #
def submit_attempt(
    attempt_id: int,
    student_id: int,
    answers: object,
    auto_submitted: bool,
) -> dict[str, Any]:
    attempt = _owned_attempt(attempt_id, student_id)
    if attempt["is_submitted"]:
        raise AlreadySubmitted("This quiz was already submitted.", attempt_id)
    quiz = _get_quiz(attempt["quiz_id"])
    if quiz is None:
        raise QuizNotFound("Quiz not found.")

    questions = _load_questions(quiz["id"])
    valid_ids = {str(q["id"]) for q in questions}
    final_answers = {
        **_clean_answers(_load_json_object(attempt["answers_json"]), valid_ids),
        **_clean_answers(answers, valid_ids),  # the student's latest draft wins
    }
    policy = get_quiz_policy(quiz["id"])
    result = grading.grade_submission(questions, final_answers, policy=policy)

    now = _now()
    late = _is_late(now, compute_deadline(attempt["started_at"], quiz["duration_minutes"], quiz["end_time"]))

    saved = _repo().submit(  # answers, marks, score, flags: all or nothing
        attempt_id,
        answers_json=json.dumps(final_answers),
        marks_json=json.dumps(result.marks),
        score=result.score,
        max_score=result.max_score,
        submitted_at=_iso(now),
        is_late=late,
        auto_submitted=auto_submitted,
    )
    if not saved:  # lost a race with a parallel submit
        raise AlreadySubmitted("This quiz was already submitted.", attempt_id)

    return {
        "attempt_id": attempt_id,
        "quiz_title": quiz["title"],
        "score": result.score,
        "max_score": result.max_score,
        "submitted_display": _display(now),
        "is_late": late,
        "auto_submitted": auto_submitted,
    }


# --------------------------------------------------------------------------- #
# FR14: instructor mark adjustment
# --------------------------------------------------------------------------- #
def get_attempt_for_grading(attempt_id: int) -> dict[str, Any]:
    attempt = _repo().find_attempt_for_grading(attempt_id)
    if attempt is None:
        raise AttemptNotFound("Attempt not found.")
    policy = get_quiz_policy(attempt["quiz_id"])
    answers = _load_json_object(attempt["answers_json"])
    marks = _load_json_object(attempt["marks_json"])
    items = []
    for question in _load_questions(attempt["quiz_id"]):
        key = str(question["id"])
        points = float(question["points"])
        items.append(
            {
                "id": question["id"],
                "prompt": question["prompt"],
                "student_answer": answers.get(key),
                "correct_answer": question["correct_answer"],
                "points": question["points"],
                "min_mark": round(-0.25 * points, 2) if policy == "negative" else 0,
                "mark": marks.get(key, 0),
            }
        )
    return {
        "attempt": attempt,
        "policy": policy,
        "student_name": attempt["student_name"] or attempt["student_username"],
        "quiz_title": attempt["quiz_title"],
        "submitted_display": _display(attempt["submitted_at"]),
        "items": items,
    }


def adjust_marks(attempt_id: int, raw_marks: Mapping[str, object]) -> float:
    """Validate and save instructor marks; returns the recalculated total score."""
    attempt = _get_attempt(attempt_id)
    if attempt is None:
        raise AttemptNotFound("Attempt not found.")
    if not attempt["is_submitted"]:
        raise InvalidMarks("This attempt has not been submitted yet.")

    policy = get_quiz_policy(attempt["quiz_id"])
    points = {str(q["id"]): float(q["points"]) for q in _load_questions(attempt["quiz_id"])}
    try:
        new_marks = grading.validate_marks(
            raw_marks, points, _load_json_object(attempt["marks_json"]), policy=policy
        )
    except grading.InvalidMarkError as exc:
        raise InvalidMarks(str(exc)) from None

    total = grading.calculate_total(new_marks)
    _repo().save_marks(attempt_id, json.dumps(new_marks), total)
    return total
