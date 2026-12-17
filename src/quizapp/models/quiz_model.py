from quizapp.models.database import get_db


def recalculate_quiz_points(db, quiz_id: int) -> int:
    total = db.execute(
        "SELECT COALESCE(SUM(points), 0) FROM quiz_questions WHERE quiz_id = ?", (quiz_id,)
    ).fetchone()[0]
    db.execute("UPDATE quizzes SET total_points = ? WHERE id = ?", (total, quiz_id))
    return total


def create_quiz(title: str, description: str = ""):
    db = get_db()
    cur = db.execute(
        "INSERT INTO quizzes (title, description, is_published, total_points) VALUES (?, ?, 0, 0)",
        (title, description),
    )
    db.commit()
    return {
        "id": cur.lastrowid,
        "title": title,
        "description": description,
        "is_published": False,
        "total_points": 0,
    }


def update_quiz(quiz_id: int, title: str, description):
    db = get_db()
    quiz = db.execute("SELECT * FROM quizzes WHERE id = ?", (quiz_id,)).fetchone()
    if not quiz:
        return None
    new_title = (title or quiz["title"]).strip()
    new_desc = quiz["description"] if description is None else description
    db.execute("UPDATE quizzes SET title = ?, description = ? WHERE id = ?", (new_title, new_desc, quiz_id))
    db.commit()
    return {"id": quiz_id, "title": new_title, "description": new_desc}


def attach_question(quiz_id: int, question_id: int, points=None):
    db = get_db()
    if not db.execute("SELECT id FROM quizzes WHERE id = ?", (quiz_id,)).fetchone():
        return "quiz_not_found", None
    q = db.execute("SELECT id, points FROM questions WHERE id = ?", (question_id,)).fetchone()
    if not q:
        return "question_not_found", None
    pts = int(points if points is not None else q["points"])
    db.execute(
        "INSERT OR REPLACE INTO quiz_questions (quiz_id, question_id, points) VALUES (?, ?, ?)",
        (quiz_id, question_id, pts),
    )
    total = recalculate_quiz_points(db, quiz_id)
    db.commit()
    return "ok", {"quiz_id": quiz_id, "question_id": question_id, "total_points": total}


def detach_question(quiz_id: int, question_id: int):
    db = get_db()
    db.execute("DELETE FROM quiz_questions WHERE quiz_id = ? AND question_id = ?", (quiz_id, question_id))
    total = recalculate_quiz_points(db, quiz_id)
    db.commit()
    return {"quiz_id": quiz_id, "detached_question_id": question_id, "total_points": total}


def set_schedule(quiz_id: int, start_iso: str, end_iso: str):
    db = get_db()
    if not db.execute("SELECT id FROM quizzes WHERE id = ?", (quiz_id,)).fetchone():
        return None
    db.execute(
        "UPDATE quizzes SET start_time = ?, end_time = ? WHERE id = ?",
        (start_iso, end_iso, quiz_id),
    )
    db.commit()
    return {"quiz_id": quiz_id, "start_time": start_iso, "end_time": end_iso}


def publish_quiz(quiz_id: int, publish: bool):
    db = get_db()
    quiz = db.execute("SELECT * FROM quizzes WHERE id = ?", (quiz_id,)).fetchone()
    if not quiz:
        return "not_found", None
    if publish:
        q_count = db.execute("SELECT COUNT(*) FROM quiz_questions WHERE quiz_id = ?", (quiz_id,)).fetchone()[0]
        if q_count == 0:
            return "no_questions", None
        if not quiz["start_time"] or not quiz["end_time"]:
            return "no_schedule", None
    db.execute("UPDATE quizzes SET is_published = ? WHERE id = ?", (1 if publish else 0, quiz_id))
    db.commit()
    return "ok", {"quiz_id": quiz_id, "is_published": publish}