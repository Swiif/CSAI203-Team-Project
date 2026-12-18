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