"""Quiz builder rules and SQL (FR6, FR7, FR8, FR10, FR18, FR19).

Every function that changes or reads a quiz on behalf of a user checks that the
user may manage it: the owner (instructor_id) or an admin. Problems are raised
as the service errors in models/services/errors.py; their messages are safe to
show to the user, so the controller only has to flash them.
"""
import sqlite3
from datetime import datetime

from quizapp.models.repositories.quiz_repository import QuizRepository


def _repo() -> QuizRepository:
    return QuizRepository()
from quizapp.models.services.errors import ConflictError, ForbiddenError, NotFoundError, ValidationError

DT_FORMAT = "%Y-%m-%dT%H:%M"  # what <input type="datetime-local"> sends
MAX_TITLE = 200
MAX_DESCRIPTION = 2000
MAX_DURATION = 1440  # minutes (24 hours); also keeps the number inside SQLite's integer range
MAX_POINTS = 1000
STATUS_FILTERS = ("all", "draft", "published")


# ---------------------------------------------------------------- helpers
def recalculate_quiz_points(db, quiz_id: int) -> int:
    return _repo().recalculate_total_points(quiz_id, conn=db)


def get_quiz(quiz_id: int):
    return _repo().find_by_id(quiz_id)


def get_manageable_quiz(user: dict, quiz_id: int):
    """The quiz row if this user may manage it; NotFoundError / ForbiddenError otherwise."""
    quiz = get_quiz(quiz_id)
    if quiz is None:
        raise NotFoundError("Quiz not found.")
    if user["role"] != "admin" and quiz["instructor_id"] != user["id"]:
        raise ForbiddenError("You can only change your own quizzes.")
    return quiz


def count_submissions(quiz_id: int) -> int:
    return _repo().count_submissions(quiz_id)


def count_attempts(quiz_id: int) -> int:
    return _repo().count_attempts(quiz_id)


def _parse_whole_number(text, label: str, minimum: int, maximum: int) -> int:
    try:
        value = int(str(text).strip())
    except (TypeError, ValueError):
        raise ValidationError(f"{label} must be a whole number.") from None
    if value < minimum:
        raise ValidationError(f"{label} must be at least {minimum}.")
    if value > maximum:
        raise ValidationError(f"{label} must be at most {maximum}.")
    return value


def _clean_details(title, description, duration_text):
    title = (title or "").strip()
    description = (description or "").strip()
    if not title:
        raise ValidationError("The quiz title is required.")
    if len(title) > MAX_TITLE:
        raise ValidationError(f"The title can have at most {MAX_TITLE} characters.")
    if len(description) > MAX_DESCRIPTION:
        raise ValidationError(f"The description can have at most {MAX_DESCRIPTION} characters.")
    duration = _parse_whole_number(duration_text, "The duration", 1, MAX_DURATION)
    return title, description, duration


def _parse_time(text, label: str) -> datetime:
    for fmt in (DT_FORMAT, "%Y-%m-%dT%H:%M:%S"):
        try:
            return datetime.strptime((text or "").strip(), fmt)
        except ValueError:
            continue
    raise ValidationError(f"Enter a valid {label} date and time.")


# ---------------------------------------------------------------- FR6 create / edit / list
def list_quizzes(user: dict, status: str = "all") -> list[dict]:
    """Instructors see their own quizzes, admins see all. status: all | draft | published."""
    instructor_id = None if user["role"] == "admin" else user["id"]
    return _repo().list_for_user(instructor_id, status)


def create_quiz(user: dict, title, description, duration_text, show_feedback: bool) -> int:
    title, description, duration = _clean_details(title, description, duration_text)
    return _repo().create(title, description, duration, show_feedback, user["id"])


def update_quiz(user: dict, quiz_id: int, title, description, duration_text, show_feedback: bool) -> None:
    get_manageable_quiz(user, quiz_id)
    title, description, duration = _clean_details(title, description, duration_text)
    _repo().update_details(quiz_id, title, description, duration, show_feedback)


# ---------------------------------------------------------------- FR7 attach questions
def bank_with_selection(quiz_id: int) -> list[dict]:
    """Every question in the bank, with the points it has in this quiz (None = not attached)."""
    return _repo().bank_with_selection(quiz_id)


def set_questions(user: dict, quiz_id: int, points_by_question: dict) -> int:
    """Make the quiz contain exactly these questions ({question_id: points text}).

    Returns the new total points. Nothing is saved if any value is invalid.
    """
    quiz = get_manageable_quiz(user, quiz_id)
    if quiz["is_published"]:
        raise ConflictError("Unpublish the quiz before changing its questions.")
    if count_attempts(quiz_id):
        raise ConflictError("This quiz already has attempts, so its questions can no longer change.")

    repo = _repo()
    known = repo.known_question_ids()
    cleaned = {}
    for question_id, text in points_by_question.items():
        if question_id not in known:
            raise ValidationError("One of the selected questions does not exist any more.")
        cleaned[question_id] = _parse_whole_number(text, "Points", 1, MAX_POINTS)

    return repo.save_questions(quiz_id, cleaned)


# ---------------------------------------------------------------- FR8 schedule
def set_schedule(user: dict, quiz_id: int, start_text, end_text) -> None:
    get_manageable_quiz(user, quiz_id)
    start = _parse_time(start_text, "start")
    end = _parse_time(end_text, "end")
    if end <= start:
        raise ValidationError("The end time must be after the start time.")  # nothing is saved
    _repo().set_schedule(quiz_id, start.strftime(DT_FORMAT), end.strftime(DT_FORMAT))


def has_valid_schedule(quiz) -> bool:
    try:
        start = datetime.strptime(quiz["start_time"] or "", DT_FORMAT)
        end = datetime.strptime(quiz["end_time"] or "", DT_FORMAT)
    except ValueError:
        return False
    return end > start


# ---------------------------------------------------------------- FR10 publish / unpublish
def set_published(user: dict, quiz_id: int, publish: bool) -> None:
    quiz = get_manageable_quiz(user, quiz_id)
    if publish:
        question_count = _repo().count_questions(quiz_id)
        if question_count == 0:
            raise ValidationError("Add at least one question before publishing.")
        if not has_valid_schedule(quiz):
            raise ValidationError("Set a valid start and end time before publishing.")
    _repo().set_published(quiz_id, publish)


# ---------------------------------------------------------------- delete
def delete_quiz(user: dict, quiz_id: int) -> str:
    quiz = get_manageable_quiz(user, quiz_id)
    if count_attempts(quiz_id):
        raise ConflictError("This quiz has student attempts, so it cannot be deleted. Unpublish it instead.")
    _repo().delete(quiz_id)
    return quiz["title"]


# ---------------------------------------------------------------- FR18 summary, FR19 CSV
def _percentage(score, max_score):
    if not max_score:
        return None
    return round(100 * (score or 0) / max_score, 1)


def quiz_summary(user: dict, quiz_id: int, search: str = "") -> dict:
    """Numbers over every submission, plus the student rows (filtered by name when searching)."""
    quiz = get_manageable_quiz(user, quiz_id)
    repo = _repo()
    stats = repo.summary_stats(quiz_id)

    rows = []
    for row in repo.summary_rows(quiz_id, search):
        item = dict(row)
        item["name"] = item["full_name"] or item["username"]
        item["percentage"] = _percentage(item["score"], item["max_score"])
        rows.append(item)

    return {
        "quiz": quiz,
        "submissions": stats["n"],
        "average": round(stats["average"], 2) if stats["n"] else None,
        "highest": stats["highest"] if stats["n"] else None,
        "lowest": stats["lowest"] if stats["n"] else None,
        "rows": rows,
        "search": search,
    }


CSV_HEADER = ["Student", "Username", "Score", "Max score", "Percentage", "Submitted at", "Late"]


def _safe_cell(value):
    """Stop spreadsheet programs from running a name like '=HYPERLINK(...)' as a formula."""
    text = "" if value is None else str(value)
    return "'" + text if text[:1] in ("=", "+", "-", "@") else text


def export_rows(user: dict, quiz_id: int) -> list[list]:
    """Header plus one row per submission (all of them, no search filter)."""
    summary = quiz_summary(user, quiz_id)
    rows = [CSV_HEADER]
    for r in summary["rows"]:
        rows.append([
            _safe_cell(r["name"]),
            _safe_cell(r["username"]),
            r["score"] if r["score"] is not None else 0,
            r["max_score"] if r["max_score"] is not None else "",
            r["percentage"] if r["percentage"] is not None else "",
            r["submitted_at"] or "",
            "Yes" if r["is_late"] else "No",
        ])
    return rows


def duplicate_quiz(user: dict, quiz_id: int) -> int:
    """Duplicate a quiz and its questions as a new draft owned by user."""
    original = get_manageable_quiz(user, quiz_id)
    new_title = f"Copy of {original['title']}"[:MAX_TITLE]

    return _repo().duplicate(original, new_title, user["id"])
