from datetime import datetime
from flask import Blueprint, g, jsonify, request
from controllers.auth_controller import auth_required
from models.db import get_db

quiz_bp = Blueprint("quizzes", __name__)


def _cols(db, table):
    return {row["name"] for row in db.execute(f"PRAGMA table_info({table})").fetchall()}


@quiz_bp.get("/api/quizzes")
@auth_required
def list_quizzes():
    db = get_db()
    q_cols = _cols(db, "quizzes")
    status_expr = "status" if "status" in q_cols else ("is_published" if "is_published" in q_cols else "'draft'")
    rows = db.execute(
        f"""
        SELECT q.id, q.title, {status_expr} AS raw_status,
               (SELECT COUNT(*) FROM quiz_questions qq WHERE qq.quiz_id = q.id) AS question_count
        FROM quizzes q
        ORDER BY q.id ASC
        """
    ).fetchall()

    quizzes = []
    for r in rows:
        raw = r["raw_status"]
        if isinstance(raw, int):
            status = "published" if raw == 1 else "draft"
        else:
            status = str(raw or "draft")
        quizzes.append({
            "id": r["id"],
            "title": r["title"],
            "status": status,
            "question_count": r["question_count"],
        })
    return jsonify({"quizzes": quizzes}), 200


@quiz_bp.post("/api/quizzes")
@auth_required
def create_quiz():
    data = request.get_json(silent=True) or {}
    title = (data.get("title") or "").strip()
    if not title:
        return jsonify({"message": "Quiz title is required."}), 400

    db = get_db()
    q_cols = _cols(db, "quizzes")
    cols = ["title"]
    vals = [title]

    if "instructor_id" in q_cols:
        cols.append("instructor_id")
        vals.append(g.user["id"])
    elif "created_by" in q_cols:
        cols.append("created_by")
        vals.append(g.user["id"])

    if "status" in q_cols:
        cols.append("status")
        vals.append("draft")
    elif "is_published" in q_cols:
        cols.append("is_published")
        vals.append(0)

    placeholders = ", ".join(["?"] * len(cols))
    cur = db.execute(f"INSERT INTO quizzes ({', '.join(cols)}) VALUES ({placeholders})", vals)
    db.commit()
    return jsonify({"id": cur.lastrowid, "title": title, "status": "draft"}), 201


@quiz_bp.post("/api/quizzes/<int:quiz_id>/questions")
@auth_required
def attach_question(quiz_id):
    data = request.get_json(silent=True) or {}
    question_id = data.get("question_id")
    if not question_id:
        return jsonify({"message": "Question ID is required."}), 400

    db = get_db()
    quiz = db.execute("SELECT id FROM quizzes WHERE id = ?", (quiz_id,)).fetchone()
    if not quiz:
        return jsonify({"message": f"Quiz #{quiz_id} does not exist."}), 404

    question = db.execute("SELECT id FROM questions WHERE id = ?", (question_id,)).fetchone()
    if not question:
        return jsonify({"message": f"Question #{question_id} does not exist."}), 404

    exists = db.execute(
        "SELECT 1 FROM quiz_questions WHERE quiz_id = ? AND question_id = ?",
        (quiz_id, question_id),
    ).fetchone()
    if exists:
        return jsonify({"message": f"Question #{question_id} is already attached to Quiz #{quiz_id}."}), 409

    qq_cols = _cols(db, "quiz_questions")
    if "position" in qq_cols:
        cnt = db.execute("SELECT COUNT(*) AS c FROM quiz_questions WHERE quiz_id = ?", (quiz_id,)).fetchone()["c"]
        db.execute(
            "INSERT INTO quiz_questions (quiz_id, question_id, position) VALUES (?, ?, ?)",
            (quiz_id, question_id, cnt + 1),
        )
    else:
        db.execute(
            "INSERT INTO quiz_questions (quiz_id, question_id) VALUES (?, ?)",
            (quiz_id, question_id),
        )
    db.commit()
    return jsonify({"message": f"Question #{question_id} attached to Quiz #{quiz_id}."}), 201


@quiz_bp.patch("/api/quizzes/<int:quiz_id>/schedule")
@auth_required
def schedule_quiz(quiz_id):
    data = request.get_json(silent=True) or {}
    db = get_db()
    quiz = db.execute("SELECT id FROM quizzes WHERE id = ?", (quiz_id,)).fetchone()
    if not quiz:
        return jsonify({"message": f"Quiz #{quiz_id} not found."}), 404

    q_cols = _cols(db, "quizzes")
    updates = []
    vals = []
    for field in ("start_at", "end_at", "duration_minutes"):
        if field in q_cols and field in data:
            updates.append(f"{field} = ?")
            vals.append(data[field])

    if updates:
        vals.append(quiz_id)
        db.execute(f"UPDATE quizzes SET {', '.join(updates)} WHERE id = ?", vals)
        db.commit()
    return jsonify({"message": f"Quiz #{quiz_id} schedule updated."}), 200


@quiz_bp.patch("/api/quizzes/<int:quiz_id>/publish")
@auth_required
def publish_quiz(quiz_id):
    db = get_db()
    quiz = db.execute("SELECT id FROM quizzes WHERE id = ?", (quiz_id,)).fetchone()
    if not quiz:
        return jsonify({"message": f"Quiz #{quiz_id} not found."}), 404

    cnt = db.execute("SELECT COUNT(*) AS c FROM quiz_questions WHERE quiz_id = ?", (quiz_id,)).fetchone()["c"]
    if cnt == 0:
        return jsonify({"message": f"Attach at least one question to Quiz #{quiz_id} before publishing."}), 400

    q_cols = _cols(db, "quizzes")
    if "status" in q_cols:
        db.execute("UPDATE quizzes SET status = 'published' WHERE id = ?", (quiz_id,))
    elif "is_published" in q_cols:
        db.execute("UPDATE quizzes SET is_published = 1 WHERE id = ?", (quiz_id,))
    if "published_at" in q_cols:
        db.execute("UPDATE quizzes SET published_at = ? WHERE id = ?", (datetime.utcnow().isoformat(), quiz_id))

    db.commit()
    return jsonify({"message": f"Quiz #{quiz_id} is now published!"}), 200


@quiz_bp.delete("/api/quizzes/<int:quiz_id>")
@auth_required
def delete_quiz(quiz_id):
    db = get_db()
    quiz = db.execute("SELECT id, title FROM quizzes WHERE id = ?", (quiz_id,)).fetchone()
    if not quiz:
        return jsonify({"message": f"Quiz #{quiz_id} not found."}), 404

    db.execute("DELETE FROM quiz_questions WHERE quiz_id = ?", (quiz_id,))
    if _cols(db, "attempts"):
        db.execute("DELETE FROM attempts WHERE quiz_id = ?", (quiz_id,))
    db.execute("DELETE FROM quizzes WHERE id = ?", (quiz_id,))
    db.commit()
    return jsonify({"message": f"Deleted Quiz #{quiz_id} ('{quiz['title']}')."}), 200