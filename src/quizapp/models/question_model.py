import json
import sqlite3
from quizapp.models.database import get_db, now_utc


def create_question(prompt: str, q_type: str, options: list, correct_answer: str, points: int, tag_ids: list):
    db = get_db()
    cur = db.execute(
        """
        INSERT INTO questions (prompt, q_type, options_json, correct_answer, points, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (prompt, q_type, json.dumps(options), correct_answer, points, now_utc().isoformat()),
    )
    q_id = cur.lastrowid
    for tid in tag_ids:
        if db.execute("SELECT id FROM tags WHERE id = ?", (tid,)).fetchone():
            db.execute("INSERT OR IGNORE INTO question_tags (question_id, tag_id) VALUES (?, ?)", (q_id, tid))
    db.commit()
    return {"id": q_id, "prompt": prompt, "q_type": q_type, "points": points}


def list_questions(search: str = "", q_type: str = "", tag_id=None):
    db = get_db()
    rows = db.execute("SELECT * FROM questions ORDER BY id DESC").fetchall()
    result = []
    for r in rows:
        q_tags = [
            dict(t)
            for t in db.execute(
                "SELECT t.id, t.name FROM tags t JOIN question_tags qt ON t.id = qt.tag_id WHERE qt.question_id = ?",
                (r["id"],),
            ).fetchall()
        ]
        if search and search.lower() not in r["prompt"].lower():
            continue
        if q_type and r["q_type"] != q_type:
            continue
        if tag_id and not any(str(t["id"]) == str(tag_id) for t in q_tags):
            continue
        result.append(
            {
                "id": r["id"],
                "prompt": r["prompt"],
                "q_type": r["q_type"],
                "options": json.loads(r["options_json"] or "[]"),
                "points": r["points"],
                "tags": q_tags,
                "points": r["points"],
                "correct_answer": r["correct_answer"],
            }
        )
    return result


def delete_question(question_id: int) -> str:
    db = get_db()
    if not db.execute("SELECT id FROM questions WHERE id = ?", (question_id,)).fetchone():
        return "not_found"
    if db.execute("SELECT 1 FROM quiz_questions WHERE question_id = ?", (question_id,)).fetchone():
        return "attached"
    db.execute("DELETE FROM questions WHERE id = ?", (question_id,))
    db.commit()
    return "deleted"


def create_tag(name: str):
    db = get_db()
    try:
        cur = db.execute("INSERT INTO tags (name) VALUES (?)", (name,))
        db.commit()
        return {"id": cur.lastrowid, "name": name}
    except sqlite3.IntegrityError:
        return None


def list_tags():
    return [dict(r) for r in get_db().execute("SELECT id, name FROM tags ORDER BY name").fetchall()]


def assign_tag(question_id: int, tag_id: int) -> str:
    db = get_db()
    if not db.execute("SELECT id FROM questions WHERE id = ?", (question_id,)).fetchone():
        return "question_not_found"
    if not db.execute("SELECT id FROM tags WHERE id = ?", (tag_id,)).fetchone():
        return "tag_not_found"
    db.execute("INSERT OR IGNORE INTO question_tags (question_id, tag_id) VALUES (?, ?)", (question_id, tag_id))
    db.commit()
    return "ok"
VALID_TYPES = ("mcq", "true_false")


def validate_question(prompt, q_type, options, correct_answer, points):
    """Return an error message for the page, or None when the question is valid."""
    if not (prompt or "").strip():
        return "The question text cannot be empty."
    if q_type not in VALID_TYPES:
        return "Question type must be MCQ or True/False."
    try:
        points = int(points)
    except (TypeError, ValueError):
        return "Points must be a whole number."
    if points <= 0:
        return "Points must be greater than 0."
    if q_type == "mcq":
        clean = [o.strip() for o in options if o and o.strip()]
        if len(clean) < 2:
            return "A multiple-choice question needs at least 2 options."
        if correct_answer not in clean:
            return "The correct answer must be one of the options."
    elif correct_answer not in ("True", "False"):
        return "The correct answer must be True or False."
    return None


def get_question(question_id: int):
    db = get_db()
    row = db.execute("SELECT * FROM questions WHERE id = ?", (question_id,)).fetchone()
    if row is None:
        return None
    tags = [
        dict(t)
        for t in db.execute(
            "SELECT t.id, t.name FROM tags t JOIN question_tags qt ON t.id = qt.tag_id WHERE qt.question_id = ?",
            (question_id,),
        ).fetchall()
    ]
    return {
        "id": row["id"],
        "prompt": row["prompt"],
        "q_type": row["q_type"],
        "options": json.loads(row["options_json"] or "[]"),
        "correct_answer": row["correct_answer"],
        "points": row["points"],
        "tags": tags,
    }


def update_question(question_id, prompt, q_type, options, correct_answer, points, tag_ids):
    db = get_db()
    db.execute(
        "UPDATE questions SET prompt = ?, q_type = ?, options_json = ?, correct_answer = ?, points = ? WHERE id = ?",
        (prompt, q_type, json.dumps(options), correct_answer, points, question_id),
    )
    db.execute("DELETE FROM question_tags WHERE question_id = ?", (question_id,))
    for tid in tag_ids:
        db.execute("INSERT OR IGNORE INTO question_tags (question_id, tag_id) VALUES (?, ?)", (question_id, tid))
    db.commit()

    def prompt_exists(prompt: str, exclude_id=None) -> bool:
        row = get_db().execute(
            "SELECT id FROM questions WHERE LOWER(TRIM(prompt)) = LOWER(?) AND id != ?",
            (prompt.strip(), exclude_id or 0),
        ).fetchone()
        return row is not None
    

def prompt_exists(prompt: str, exclude_id=None) -> bool:
    row = get_db().execute(
        "SELECT id FROM questions WHERE LOWER(TRIM(prompt)) = LOWER(?) AND id != ?",
        (prompt.strip(), exclude_id or 0),
    ).fetchone()
    return row is not None
