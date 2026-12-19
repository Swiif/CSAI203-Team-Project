import sqlite3
from datetime import datetime

from quizapp.models.database import get_db
from quizapp.models.services.errors import (
    ConflictError,
    ForbiddenError,
    NotFoundError,
    ValidationError,
)

DT_FORMAT = "%Y-%m-%dT%H:%M"
MAX_TITLE = 200
MAX_DESCRIPTION = 2000
MAX_DURATION = 1440
MAX_POINTS = 1000
STATUS_FILTERS = ("all", "draft", "published")


# ------------------------------ helpers
def recalculate_quiz_points(db, quiz_id: int) -> int:
    total = db.execute(
        "SELECT COALESCE(SUM(points), 0) FROM quiz_questions WHERE quiz_id = ?",
        (quiz_id,),
    ).fetchone()[0]
    db.execute("UPDATE quizzes SET total_points = ? WHERE id = ?", (total, quiz_id))
    return total


def get_quiz(quiz_id: int):
    db = get_db()
    return db.execute("SELECT * FROM quizzes WHERE id = ?", (quiz_id,)).fetchone()


def get_manageable_quiz(user: dict, quiz_id: int):
    quiz = get_quiz(quiz_id)
    if quiz is None:
        raise NotFoundError("Quiz not found.")
    if user.get("role") != "admin" and quiz["instructor_id"] != user.get("id"):
        raise ForbiddenError("You do not have permission to manage this quiz.")
    return quiz


def count_submissions(quiz_id: int) -> int:
    return get_db().execute(
        "SELECT COUNT(*) FROM attempts WHERE quiz_id = ? AND is_submitted = 1", (quiz_id,)
    ).fetchone()[0]


def count_attempts(quiz_id: int) -> int:
    return get_db().execute(
        "SELECT COUNT(*) FROM attempts WHERE quiz_id = ?", (quiz_id,)
    ).fetchone()[0]


def _parse_whole_number(text, label: str, minimum: int, maximum: int) -> int:
    raw = str(text).strip() if text is not None else ""
    try:
        value = int(raw)
    except ValueError:
        raise ValidationError(f"{label} must be a whole number.")
    if value < minimum or value > maximum:
        raise ValidationError(f"{label} must be between {minimum} and {maximum}.")
    return value


def _clean_details(title, description, duration_text):
    clean_title = (title or "").strip()
    clean_desc = (description or "").strip()
    if not clean_title:
        raise ValidationError("Title is required.")
    if len(clean_title) > MAX_TITLE:
        raise ValidationError(f"Title must be at most {MAX_TITLE} characters.")
    if len(clean_desc) > MAX_DESCRIPTION:
        raise ValidationError(f"Description must be at most {MAX_DESCRIPTION} characters.")
    duration = _parse_whole_number(duration_text, "Duration", 1, MAX_DURATION)
    return clean_title, clean_desc, duration


def _parse_time(text, label: str) -> datetime:
    raw = (text or "").strip()
    if not raw:
        raise ValidationError(f"{label} is required.")
    try:
        return datetime.strptime(raw, DT_FORMAT)
    except ValueError:
        raise ValidationError(f"{label} must be a valid date and time.")


# ------------------------------ FR6: CRUD
def list_quizzes(user: dict, status: str = "all") -> list[dict]:
    if status not in STATUS_FILTERS:
        status = "all"
    db = get_db()
    query = "SELECT * FROM quizzes WHERE 1=1"
    params = []
    if user.get("role") != "admin":
        query += " AND instructor_id = ?"
        params.append(user.get("id"))
    if status == "draft":
        query += " AND is_published = 0"
    elif status == "published":
        query += " AND is_published = 1"
    query += " ORDER BY id DESC"
    return [dict(row) for row in db.execute(query, params).fetchall()]


def create_quiz(
    user: dict, title, description, duration_text, show_feedback: bool
) -> int:
    clean_title, clean_desc, duration = _clean_details(title, description, duration_text)
    db = get_db()
    cursor = db.execute(
        """
        INSERT INTO quizzes (title, description, instructor_id, duration_minutes, show_feedback)
        VALUES (?, ?, ?, ?, ?)
        """,
        (clean_title, clean_desc, user["id"], duration, 1 if show_feedback else 0),
    )
    db.commit()
    return cursor.lastrowid


def update_quiz(
    user: dict, quiz_id: int, title, description, duration_text, show_feedback: bool
) -> None:
    get_manageable_quiz(user, quiz_id)
    clean_title, clean_desc, duration = _clean_details(title, description, duration_text)
    db = get_db()
    db.execute(
        """
        UPDATE quizzes
        SET title = ?, description = ?, duration_minutes = ?, show_feedback = ?
        WHERE id = ?
        """,
        (clean_title, clean_desc, duration, int(bool(show_feedback)), quiz_id),
    )
    db.commit()


def delete_quiz(user: dict, quiz_id: int) -> str:
    quiz = get_manageable_quiz(user, quiz_id)
    if count_submissions(quiz_id) > 0:
        raise ConflictError("Cannot delete a quiz that already has submissions.")
    db = get_db()
    db.execute("DELETE FROM quiz_questions WHERE quiz_id = ?", (quiz_id,))
    db.execute("DELETE FROM quizzes WHERE id = ?", (quiz_id,))
    db.commit()
    return quiz["title"]


# ------------------------------ FR7: questions
def bank_with_selection(quiz_id: int) -> list[dict]:
    db = get_db()
    rows = db.execute(
        """
        SELECT q.*, qq.points AS selected_points,
               CASE WHEN qq.question_id IS NOT NULL THEN 1 ELSE 0 END AS is_selected
        FROM questions q
        LEFT JOIN quiz_questions qq
          ON qq.question_id = q.id AND qq.quiz_id = ?
        ORDER BY q.id ASC
        """,
        (quiz_id,),
    ).fetchall()
    return [dict(row) for row in rows]


def set_questions(user: dict, quiz_id: int, points_by_question: dict) -> int:
    quiz = get_manageable_quiz(user, quiz_id)
    if quiz["is_published"]:
        raise ConflictError("Cannot change questions on a published quiz.")
    if count_attempts(quiz_id) > 0:
        raise ConflictError("Cannot change questions once students have attempts.")
    db = get_db()
    known = {row[0] for row in db.execute("SELECT id FROM questions")}
    cleaned = {}
    for q_id, pts_text in (points_by_question or {}).items():
        qid = int(q_id)
        pts = _parse_whole_number(pts_text, "Points", 1, MAX_POINTS)
        if qid not in known:
            raise ValidationError(f"Question {qid} does not exist.")
        cleaned[qid] = pts

    db.execute("DELETE FROM quiz_questions WHERE quiz_id = ?", (quiz_id,))
    for qid, pts in cleaned.items():
        db.execute(
            """
            INSERT INTO quiz_questions (quiz_id, question_id, points)
            VALUES (?, ?, ?)
            """,
            (quiz_id, qid, pts),
        )
    total = recalculate_quiz_points(db, quiz_id)
    db.commit()
    return total


# ------------------------------ FR8: schedule
def set_schedule(user: dict, quiz_id: int, start_text, end_text) -> None:
    get_manageable_quiz(user, quiz_id)
    start_dt = _parse_time(start_text, "Start time")
    end_dt = _parse_time(end_text, "End time")
    if end_dt <= start_dt:
        raise ValidationError("The end time must be after the start time.")
    db = get_db()
    db.execute(
        "UPDATE quizzes SET start_time = ?, end_time = ? WHERE id = ?",
        (start_dt.strftime(DT_FORMAT), end_dt.strftime(DT_FORMAT), quiz_id),
    )
    db.commit()


def has_valid_schedule(quiz) -> bool:
    if not quiz:
        return False
    starts_at = quiz["start_time"]
    ends_at = quiz["end_time"]
    if not starts_at or not ends_at:
        return False
    try:
        return datetime.strptime(ends_at, DT_FORMAT) > datetime.strptime(starts_at, DT_FORMAT)
    except ValueError:
        return False


# ------------------------------ FR10: publish / unpublish
def set_published(user: dict, quiz_id: int, publish: bool) -> None:
    quiz = get_manageable_quiz(user, quiz_id)
    db = get_db()
    if publish:
        q_count = db.execute(
            "SELECT COUNT(*) FROM quiz_questions WHERE quiz_id = ?", (quiz_id,)
        ).fetchone()[0]
        if q_count == 0:
            raise ValidationError("Cannot publish a quiz with no questions.")
        if not has_valid_schedule(quiz):
            raise ValidationError("Set a valid start and end time before publishing.")
        recalculate_quiz_points(db, quiz_id)
        val = 1
    else:
        val = 0
    db.execute("UPDATE quizzes SET is_published = ? WHERE id = ?", (val, quiz_id))
    db.commit()


# ------------------------------ FR18: summary statistics
def _percentage(score, max_score):
    if score is None or not max_score:
        return 0.0
    return round((score / max_score) * 100, 2)


def quiz_summary(user: dict, quiz_id: int, search: str = "") -> dict:
    """Numbers over every submission, plus the student rows (filtered by name when searching)."""
    quiz = get_manageable_quiz(user, quiz_id)
    db = get_db()
    stats = db.execute(
        """SELECT COUNT(*) AS n, AVG(COALESCE(score, 0)) AS average,
                  MAX(COALESCE(score, 0)) AS highest, MIN(COALESCE(score, 0)) AS lowest
           FROM attempts WHERE quiz_id = ? AND is_submitted = 1""",
        (quiz_id,),
    ).fetchone()

    sql = """SELECT a.id AS attempt_id, u.username, u.full_name, u.full_name AS name, a.score, a.max_score,
                  a.submitted_at, a.is_late
           FROM attempts a
           JOIN users u ON u.id = a.student_id
           WHERE a.quiz_id = ? AND a.is_submitted = 1"""
    params = [quiz_id]
    term = (search or "").strip()
    if term:
        escaped = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        like = f"%{escaped}%"
        sql += " AND (u.full_name LIKE ? ESCAPE '\\' OR u.username LIKE ? ESCAPE '\\')"
        params.extend([like, like])
    sql += " ORDER BY u.full_name, u.username"

    rows = [dict(row) for row in db.execute(sql, params).fetchall()]
    for row in rows:
        row["percentage"] = _percentage(row["score"], row["max_score"])

    return {
        "quiz": quiz,
        "submissions": stats["n"],
        "average": round(stats["average"], 2) if stats["n"] else None,
        "highest": stats["highest"] if stats["n"] else None,
        "lowest": stats["lowest"] if stats["n"] else None,
        "rows": rows,
        "search": term,
    }


# ------------------------------ FR19: CSV export
def _safe_cell(value):
    text = "" if value is None else str(value)
    if text and text[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + text
    return text


def export_rows(user: dict, quiz_id: int) -> list[list]:
    summary = quiz_summary(user, quiz_id)
    rows = [["Student", "Username", "Score", "Max score", "Percentage", "Submitted at", "Late"]]
    for r in summary["rows"]:
        rows.append(
            [
                _safe_cell(r["name"]),
                _safe_cell(r["username"]),
                r["score"] if r["score"] is not None else 0,
                r["max_score"] if r["max_score"] is not None else "",
                r["percentage"] if r["percentage"] is not None else "",
                _safe_cell(r["submitted_at"]),
                "Yes" if r["is_late"] else "No",
            ]
        )
    return rows
