"""Result rules for the gradebook and the result page. All SQL is in ResultsRepository."""
import json
from datetime import datetime

from quizapp.models.repositories.results_repository import ResultsRepository


def _repo() -> ResultsRepository:
    return ResultsRepository()


def _percentage(score: int, max_score: int) -> int:
    return round(score * 100 / max_score) if max_score else 0


def student_gradebook(student_id: int):
    """Submitted attempts of one student, newest first, with the percentage."""
    result = []
    for r in _repo().submitted_attempts_of(student_id):
        score = r["score"] or 0
        max_score = r["max_score"] or 0
        result.append(
            {
                "attempt_id": r["attempt_id"],
                "title": r["title"],
                "submitted_at": r["submitted_at"],
                "score": score,
                "max_score": max_score,
                "percentage": _percentage(score, max_score),
            }
        )
    return result


def _clean_number(value):
    """3.0 -> 3, so the page shows 3 and not 3.0."""
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value


def _load_json(text):
    """Read a JSON object from the database; a broken value gives an empty dict."""
    try:
        data = json.loads(text or "{}")
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def get_result(attempt_id: int, student_id: int):
    """One submitted attempt of this student, or None (FR16)."""
    repo = _repo()
    r = repo.find_submitted_attempt(attempt_id, student_id)
    if r is None:
        return None
    score = r["score"] or 0
    max_score = r["max_score"] or 0
    time_taken = ""
    if r["started_at"] and r["submitted_at"]:
        secs = int(
            (
                datetime.fromisoformat(r["submitted_at"])
                - datetime.fromisoformat(r["started_at"])
            ).total_seconds()
        )
        time_taken = f"{secs // 60} min {secs % 60} s"

    show_feedback = bool(r["show_feedback"])
    questions = []
    if show_feedback:
        answers = _load_json(r["answers_json"])
        marks = _load_json(r["marks_json"])
        for row in repo.quiz_questions(r["quiz_id"]):
            key = str(row["question_id"])
            questions.append(
                {
                    "prompt": row["prompt"],
                    "your_answer": answers.get(key) or "Not answered",
                    "correct_answer": row["correct_answer"],
                    "marks": _clean_number(marks.get(key, 0)),
                    "points": row["points"],
                }
            )

    return {
        "attempt_id": r["attempt_id"],
        "title": r["title"],
        "submitted_at": r["submitted_at"],
        "is_late": bool(r["is_late"]),
        "score": score,
        "max_score": max_score,
        "percentage": _percentage(score, max_score),
        "time_taken": time_taken,
        "show_feedback": show_feedback,
        "questions": questions,
    }