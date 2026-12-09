import json
from datetime import datetime
from flask import Blueprint, g, jsonify, request
from controllers.auth_controller import auth_required
from models.db import get_db

submission_bp = Blueprint("submissions", __name__)


def _cols(db, table):
    return {row["name"] for row in db.execute(f"PRAGMA table_info({table})").fetchall()}


@submission_bp.post("/api/quizzes/<int:quiz_id>/attempts")
@submission_bp.post("/api/attempts")
@auth_required
def start_attempt(quiz_id=None):
    data = request.get_json(silent=True) or {}
    qid = quiz_id or data.get("quiz_id")
    db = get_db()

    quiz = db.execute("SELECT * FROM quizzes WHERE id = ?", (qid,)).fetchone()
    if not quiz:
        return jsonify({"message": f"Quiz #{qid} does not exist."}), 404

    q_cols = _cols(db, "quizzes")
    if "status" in q_cols and quiz["status"] != "published":
        return jsonify({"message": f"Quiz #{qid} is still a Draft. Publish it first in Instructor Studio."}), 400
    if "is_published" in q_cols and not quiz["is_published"]:
        return jsonify({"message": f"Quiz #{qid} is still a Draft. Publish it first in Instructor Studio."}), 400

    questions = db.execute(
        """
        SELECT q.id, q.prompt, q.q_type, q.points
        FROM questions q
        JOIN quiz_questions qq ON qq.question_id = q.id
        WHERE qq.quiz_id = ?
        ORDER BY qq.rowid ASC
        """,
        (qid,),
    ).fetchall()

    if not questions:
        return jsonify({"message": f"Quiz #{qid} has no attached questions yet."}), 400

    a_cols = _cols(db, "attempts")
    cols = ["quiz_id"]
    vals = [qid]

    if "student_id" in a_cols:
        cols.append("student_id")
        vals.append(g.user["id"])
    elif "user_id" in a_cols:
        cols.append("user_id")
        vals.append(g.user["id"])

    if "status" in a_cols:
        cols.append("status")
        vals.append("in_progress")

    if "started_at" in a_cols:
        cols.append("started_at")
        vals.append(datetime.utcnow().isoformat())

    placeholders = ", ".join(["?"] * len(cols))
    cur = db.execute(f"INSERT INTO attempts ({', '.join(cols)}) VALUES ({placeholders})", vals)
    db.commit()

    return jsonify({
        "attempt": {"id": cur.lastrowid, "quiz_id": qid, "status": "in_progress"},
        "quiz_title": quiz["title"],
        "questions": [dict(q) for q in questions],
    }), 201


@submission_bp.post("/api/attempts/<int:attempt_id>/submit")
@auth_required
def submit_attempt(attempt_id):
    data = request.get_json(silent=True) or {}
    answers = data.get("answers") or {}
    db = get_db()

    attempt = db.execute("SELECT * FROM attempts WHERE id = ?", (attempt_id,)).fetchone()
    if not attempt:
        return jsonify({"message": f"Attempt #{attempt_id} not found."}), 404

    questions = db.execute(
        """
        SELECT q.id, q.correct_answer, q.points
        FROM questions q
        JOIN quiz_questions qq ON qq.question_id = q.id
        WHERE qq.quiz_id = ?
        """,
        (attempt["quiz_id"],),
    ).fetchall()

    score = 0
    max_score = 0
    for q in questions:
        pts = q["points"] or 0
        max_score += pts
        given = str(answers.get(str(q["id"]), "")).strip().lower()
        expected = str(q["correct_answer"] or "").strip().lower()
        if given and given == expected:
            score += pts

    a_cols = _cols(db, "attempts")
    updates = []
    vals = []
    if "status" in a_cols:
        updates.append("status = ?")
        vals.append("submitted")
    if "score" in a_cols:
        updates.append("score = ?")
        vals.append(score)
    if "answers_json" in a_cols:
        updates.append("answers_json = ?")
        vals.append(json.dumps(answers))
    if "submitted_at" in a_cols:
        updates.append("submitted_at = ?")
        vals.append(datetime.utcnow().isoformat())

    if updates:
        vals.append(attempt_id)
        db.execute(f"UPDATE attempts SET {', '.join(updates)} WHERE id = ?", vals)
        db.commit()

    return jsonify({"attempt_id": attempt_id, "score": score, "max_score": max_score}), 200