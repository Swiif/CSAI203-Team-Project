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


def get_result(attempt_id: int, student_id: int):
    """One submitted attempt of this student, or None."""
    r = get_db().execute(
        """
        SELECT a.id AS attempt_id, q.title, a.started_at, a.submitted_at,
               a.is_late, a.score, a.max_score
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
    return {
        "attempt_id": r["attempt_id"],
        "title": r["title"],
        "submitted_at": r["submitted_at"],
        "is_late": bool(r["is_late"]),
        "score": score,
        "max_score": max_score,
        "percentage": percentage,
        "time_taken": time_taken,
    }