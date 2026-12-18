import json
import sqlite3
from flask import jsonify, request
from quizapp.controllers.decorators import auth_required, role_required
from quizapp.models.database import get_db

from quizapp.controllers.questions import bp


def _ensure_tag_column(db):
    try:
        db.execute("ALTER TABLE questions ADD COLUMN tag TEXT DEFAULT 'general'")
        db.commit()
    except sqlite3.OperationalError:
        pass


@bp.get("/api/tags")
@auth_required
def list_tags():
    db = get_db()
    rows = db.execute("SELECT id, name FROM tags ORDER BY id ASC").fetchall()
    return jsonify({"tags": [dict(r) for r in rows]}), 200


@bp.post("/api/tags")
@auth_required
def create_tag():
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    if not name:
        return jsonify({"message": "Tag name is required"}), 400
    db = get_db()
    existing = db.execute("SELECT id FROM tags WHERE LOWER(TRIM(name)) = LOWER(?)", (name,)).fetchone()
    if existing:
        return jsonify({"message": f"Tag '{name}' already exists!"}), 409
    cur = db.execute("INSERT INTO tags (name) VALUES (?)", (name,))
    db.commit()
    return jsonify({"id": cur.lastrowid, "name": name}), 201


@bp.get("/api/questions")
@auth_required
def list_questions():
    db = get_db()
    _ensure_tag_column(db)
    rows = db.execute(
        "SELECT id, COALESCE(tag, 'general') AS tag, prompt, q_type, correct_answer, points FROM questions ORDER BY id ASC"
    ).fetchall()
    return jsonify({"questions": [dict(r) for r in rows]}), 200


@bp.post("/api/questions")
@role_required("instructor", "admin")
def create_question():
    data = request.get_json(silent=True) or {}
    prompt = (data.get("prompt") or "").strip()
    tag = (data.get("tag") or "general").strip()
    q_type = (data.get("q_type") or "mcq").strip()
    correct_answer = str(data.get("correct_answer") or "").strip()
    options = data.get("options") or []

    try:
        points = int(data.get("points", 5))
    except (TypeError, ValueError):
        return jsonify({"message": "Points must be a whole number"}), 400
    if points <= 0:
        return jsonify({"message": "Points must be greater than 0"}), 400
    if q_type not in ("mcq", "true_false"):
        return jsonify({"message": "Question type must be mcq or true_false"}), 400

    if not prompt or not correct_answer:
        return jsonify({"message": "Question prompt and answer are required"}), 400

    db = get_db()
    _ensure_tag_column(db)

    # Block duplicate question (same prompt, or same prompt + tag + answer)
    existing = db.execute(
        "SELECT id FROM questions WHERE LOWER(TRIM(prompt)) = LOWER(?)",
        (prompt,),
    ).fetchone()
    if existing:
        return jsonify({"message": f"Duplicate blocked: '{prompt}' already exists in the Question Bank!"}), 409

    cur = db.execute(
        "INSERT INTO questions (tag, prompt, q_type, options_json, correct_answer, points, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?, datetime('now'))",
        (tag, prompt, q_type, json.dumps(options), correct_answer, points),
    )
    db.commit()
    return jsonify({
        "id": cur.lastrowid,
        "tag": tag,
        "prompt": prompt,
        "q_type": q_type,
        "correct_answer": correct_answer,
        "points": points,
    }), 201