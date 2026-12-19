from quizapp.models.database import get_db
from quizapp.models.repositories.results_repository import ResultsRepository


def add_attempt(app, student_id, title, submitted_at="2026-12-18T10:30:00", submitted=1):
    """Insert a quiz and one attempt of the student; return (quiz_id, attempt_id)."""
    with app.app_context():
        db = get_db()
        quiz_id = db.execute("INSERT INTO quizzes (title) VALUES (?)", (title,)).lastrowid
        attempt_id = db.execute(
            "INSERT INTO attempts (quiz_id, student_id, started_at, submitted_at, is_submitted, score, max_score) "
            "VALUES (?, ?, '2026-12-18T10:00:00', ?, ?, 8, 10)",
            (quiz_id, student_id, submitted_at, submitted),
        ).lastrowid
        db.commit()
        return quiz_id, attempt_id


def test_submitted_attempts_are_newest_first_and_only_mine(app, find_user, make_user):
    me = find_user("student").id
    other = make_user("other_student", role="student").id
    add_attempt(app, me, "Old quiz", submitted_at="2026-12-17T10:00:00")
    add_attempt(app, me, "New quiz", submitted_at="2026-12-18T10:00:00")
    add_attempt(app, me, "Unfinished quiz", submitted=0)
    add_attempt(app, other, "Someone else's quiz")
    with app.app_context():
        rows = ResultsRepository().submitted_attempts_of(me)
    assert [row["title"] for row in rows] == ["New quiz", "Old quiz"]


def test_find_submitted_attempt_only_returns_my_submitted_attempt(app, find_user, make_user):
    me = find_user("student").id
    other = make_user("other_student", role="student").id
    _, mine = add_attempt(app, me, "Flask basics")
    _, unfinished = add_attempt(app, me, "Still going", submitted=0)
    _, theirs = add_attempt(app, other, "Not mine")
    with app.app_context():
        repo = ResultsRepository()
        found = repo.find_submitted_attempt(mine, me)
        assert found["title"] == "Flask basics"
        assert found["show_feedback"] == 1
        assert repo.find_submitted_attempt(unfinished, me) is None
        assert repo.find_submitted_attempt(theirs, me) is None
        assert repo.find_submitted_attempt(9999, me) is None


def test_quiz_questions_use_the_points_of_the_quiz(app, find_user):
    quiz_id, _ = add_attempt(app, find_user("student").id, "Points quiz")
    with app.app_context():
        db = get_db()
        question_id = db.execute(
            "INSERT INTO questions (prompt, q_type, options_json, correct_answer, points, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            ("What does MVC stand for?", "mcq", '["Model View Controller", "Main Visual Code"]',
             "Model View Controller", 1, "2026-12-18T09:00:00"),
        ).lastrowid
        db.execute(
            "INSERT INTO quiz_questions (quiz_id, question_id, points) VALUES (?, ?, ?)",
            (quiz_id, question_id, 5),
        )
        db.commit()
        rows = ResultsRepository().quiz_questions(quiz_id)
    assert len(rows) == 1
    assert rows[0]["prompt"] == "What does MVC stand for?"
    assert rows[0]["correct_answer"] == "Model View Controller"
    assert rows[0]["points"] == 5