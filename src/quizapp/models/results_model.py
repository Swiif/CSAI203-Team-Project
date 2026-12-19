import json
from datetime import datetime

from quizapp.models.database import get_db


def student_gradebook(student_id: int):
    """Submitted attempts of one student, newest first, with the percentage."""
    rows = get_db().execute(
        """
        SELECT a.id AS attempt_id, q.title, a.submitted_at, a.score, a.max_score
        FROM attempts a
        JOIN quizzes q ON q.id = a.quiz_id
        WHERE a.student_id = ? AND a.is_submitted = 1
        ORDER BY a.submitted_at DESC
        """,
        (student_id,),
    ).fetchall()
    result = []
    for r in rows:
        score = r["score"] or 0
        max_score = r["max_score"] or 0
        percentage = round(score * 100 / max_score) if max_score else 0
        result.append(
            {
                "attempt_id": r["attempt_id"],
                "title": r["title"],
                "submitted_at": r["submitted_at"],
                "score": score,
                "max_score": max_score,
                "percentage": percentage,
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
    db = get_db()
    r = db.execute(
        """
        SELECT a.id AS attempt_id, a.quiz_id, q.title, q.show_feedback,
               a.started_at, a.submitted_at, a.is_late, a.score, a.max_score,
               a.answers_json, a.marks_json
        FROM attempts a
        JOIN quizzes q ON q.id = a.quiz_id
        WHERE a.id = ? AND a.student_id = ? AND a.is_submitted = 1
        """,
        (attempt_id, student_id),
    ).fetchone()
    if r is None:
        return None
    score = r["score"] or 0
    max_score = r["max_score"] or 0
    percentage = round(score * 100 / max_score) if max_score else 0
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
        rows = db.execute(
            """
            SELECT qq.question_id, q.prompt, q.correct_answer, qq.points
            FROM quiz_questions qq
            JOIN questions q ON q.id = qq.question_id
            WHERE qq.quiz_id = ?
            ORDER BY qq.question_id
            """,
            (r["quiz_id"],),
        ).fetchall()
        for row in rows:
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
        "percentage": percentage,
        "time_taken": time_taken,
        "show_feedback": show_feedback,
        "questions": questions,
    }