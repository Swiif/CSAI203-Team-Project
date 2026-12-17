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
        if search and search not in r["prompt"].lower():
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