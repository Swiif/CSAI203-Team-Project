"""Tests for FR23: duplicate a quiz."""

from quizapp.models.database import get_db


def _create_quiz(app, owner_id: int, title: str = "Midterm Exam", published: int = 0) -> int:
    with app.app_context():
        db = get_db()
        cur = db.execute(
            """INSERT INTO quizzes
               (title, description, duration_minutes, show_feedback,
                instructor_id, is_published, start_time, end_time)
               VALUES (?, 'Desc', 30, 1, ?, ?, ?, ?)""",
            (
                title,
                owner_id,
                published,
                "2026-12-20 10:00" if published else None,
                "2026-12-20 12:00" if published else None,
            ),
        )
        quiz_id = cur.lastrowid
        # Link up to 2 existing questions if available
        q_rows = db.execute("SELECT id FROM questions LIMIT 2").fetchall()
        for idx, row in enumerate(q_rows, start=1):
            db.execute(
                "INSERT INTO quiz_questions (quiz_id, question_id, points) VALUES (?, ?, ?)",
                (quiz_id, row["id"], idx * 2.5),
            )
        db.commit()
        return quiz_id


def test_duplicate_copies_questions_and_points(app, client, login, make_user):
    inst = make_user("inst1@example.com", role="instructor")
    quiz_id = _create_quiz(app, inst.id, title="Midterm Exam")
    with app.app_context():
        db = get_db()
        original_rows = db.execute(
            "SELECT question_id, points FROM quiz_questions WHERE quiz_id = ? ORDER BY question_id",
            (quiz_id,),
        ).fetchall()

    login("inst1@example.com")
    resp = client.post(f"/quizzes/{quiz_id}/duplicate", follow_redirects=False)
    assert resp.status_code == 302
    assert "/quizzes/" in resp.headers["Location"]
    new_quiz_id = int(resp.headers["Location"].rstrip("/").split("/")[-2])

    with app.app_context():
        db = get_db()
        new_quiz = db.execute("SELECT * FROM quizzes WHERE id = ?", (new_quiz_id,)).fetchone()
        new_rows = db.execute(
            "SELECT question_id, points FROM quiz_questions WHERE quiz_id = ? ORDER BY question_id",
            (new_quiz_id,),
        ).fetchall()

    assert new_quiz is not None
    assert new_quiz["title"] == "Copy of Midterm Exam"
    assert [tuple(r) for r in new_rows] == [tuple(r) for r in original_rows]


def test_duplicate_is_draft_with_no_schedule(app, client, login, make_user):
    inst = make_user("inst2@example.com", role="instructor")
    quiz_id = _create_quiz(app, inst.id, title="Published Quiz", published=1)

    login("inst2@example.com")
    resp = client.post(f"/quizzes/{quiz_id}/duplicate", follow_redirects=False)
    assert resp.status_code == 302
    new_quiz_id = int(resp.headers["Location"].rstrip("/").split("/")[-2])

    with app.app_context():
        db = get_db()
        new_quiz = db.execute("SELECT * FROM quizzes WHERE id = ?", (new_quiz_id,)).fetchone()

    assert new_quiz["is_published"] == 0
    assert new_quiz["start_time"] is None
    assert new_quiz["end_time"] is None


def test_duplicate_does_not_modify_original(app, client, login, make_user):
    inst = make_user("inst3@example.com", role="instructor")
    quiz_id = _create_quiz(app, inst.id, title="Original Quiz", published=1)
    with app.app_context():
        db = get_db()
        before = dict(db.execute("SELECT * FROM quizzes WHERE id = ?", (quiz_id,)).fetchone())

    login("inst3@example.com")
    resp = client.post(f"/quizzes/{quiz_id}/duplicate", follow_redirects=False)
    assert resp.status_code == 302

    with app.app_context():
        db = get_db()
        after = dict(db.execute("SELECT * FROM quizzes WHERE id = ?", (quiz_id,)).fetchone())

    assert after == before


def test_duplicate_other_instructors_quiz_returns_403(app, client, login, make_user):
    owner = make_user("owner@example.com", role="instructor")
    other = make_user("other@example.com", role="instructor")
    quiz_id = _create_quiz(app, owner.id, title="Someone Elses Quiz")

    login("other@example.com")
    resp = client.post(f"/quizzes/{quiz_id}/duplicate")
    assert resp.status_code == 403


def test_duplicate_unknown_quiz_returns_404(client, login, make_user):
    make_user("inst4@example.com", role="instructor")
    login("inst4@example.com")
    resp = client.post("/quizzes/999999/duplicate")
    assert resp.status_code == 404
