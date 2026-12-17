import json
from quizapp.models.database import get_db, now_utc, parse_iso


def start_attempt(quiz_id: int, student_id: int):
    db = get_db()
    quiz = db.execute("SELECT * FROM quizzes WHERE id = ?", (quiz_id,)).fetchone()
    if not quiz:
        return "quiz_not_found", None
    if not quiz["is_published"]:
        return "not_published", None

    existing = db.execute(
        "SELECT * FROM attempts WHERE quiz_id = ? AND student_id = ?", (quiz_id, student_id)
    ).fetchone()
    if existing:
        if existing["is_submitted"]:
            return "already_submitted", {"attempt_id": existing["id"]}
        attempt_id = existing["id"]
    else:
        cur = db.execute(
            "INSERT INTO attempts (quiz_id, student_id, started_at) VALUES (?, ?, ?)",
            (quiz_id, student_id, now_utc().isoformat()),
        )
        attempt_id = cur.lastrowid
        db.commit()

    qs = db.execute(
        """
        SELECT q.id, q.prompt, q.q_type, q.options_json, qq.points
        FROM quiz_questions qq
        JOIN questions q ON q.id = qq.question_id
        WHERE qq.quiz_id = ?
        ORDER BY q.id
        """,
        (quiz_id,),
    ).fetchall()
    questions_payload = [
        {
            "id": q["id"],
            "prompt": q["prompt"],
            "q_type": q["q_type"],
            "options": json.loads(q["options_json"] or "[]"),
            "points": q["points"],
        }
        for q in qs
    ]
    return "ok", {"attempt_id": attempt_id, "quiz_id": quiz_id, "questions": questions_payload}


def submit_and_grade_attempt(attempt_id: int, user_id: int, user_role: str, answers: dict, auto_submit: bool):
    db = get_db()
    attempt = db.execute("SELECT * FROM attempts WHERE id = ?", (attempt_id,)).fetchone()
    if not attempt:
        return "not_found", None
    if attempt["student_id"] != user_id and user_role != "instructor":
        return "forbidden", None
    if attempt["is_submitted"]:
        return "duplicate", None

    quiz = db.execute("SELECT * FROM quizzes WHERE id = ?", (attempt["quiz_id"],)).fetchone()
    end_dt = parse_iso(quiz["end_time"] or "")
    current_dt = now_utc()
    is_late = 1 if (end_dt and current_dt > end_dt) else 0

    rows = db.execute(
        """
        SELECT q.id, q.correct_answer, qq.points
        FROM quiz_questions qq
        JOIN questions q ON q.id = qq.question_id
        WHERE qq.quiz_id = ?
        """,
        (attempt["quiz_id"],),
    ).fetchall()

    score = 0
    max_score = 0
    for r in rows:
        max_score += r["points"]
        submitted_val = str(answers.get(str(r["id"]), answers.get(r["id"], ""))).strip().lower()
        expected_val = str(r["correct_answer"]).strip().lower()
        if submitted_val and submitted_val == expected_val:
            score += r["points"]

    db.execute(
        """
        UPDATE attempts
        SET submitted_at = ?, is_submitted = 1, is_late = ?, auto_submitted = ?,
            answers_json = ?, score = ?, max_score = ?
        WHERE id = ?
        """,
        (
            current_dt.isoformat(),
            is_late,
            1 if (auto_submit or is_late) else 0,
            json.dumps(answers),
            score,
            max_score,
            attempt_id,
        ),
    )
    db.commit()

    return "ok", {
        "attempt_id": attempt_id,
        "is_submitted": True,
        "is_late": bool(is_late),
        "auto_submitted": bool(auto_submit or is_late),
        "score": score,
        "max_score": max_score,
    }