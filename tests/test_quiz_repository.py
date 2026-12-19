"""Unit tests for QuizRepository (Repository Pattern)."""

from quizapp.models.database import get_db
from quizapp.models.repositories.quiz_repository import QuizRepository


def test_create_find_and_exists(app, make_user):
    inst = make_user("repo1@example.com", role="instructor")
    with app.app_context():
        repo = QuizRepository()
        quiz_id = repo.create(
            title="Repo Quiz",
            description="Testing repository",
            duration_minutes=45,
            show_feedback=True,
            instructor_id=inst.id,
        )
        assert repo.exists(quiz_id) is True
        row = repo.find_by_id(quiz_id)
        assert row is not None
        assert row["title"] == "Repo Quiz"
        assert row["duration_minutes"] == 45
        assert row["is_published"] == 0


def test_update_schedule_and_publish(app, make_user):
    inst = make_user("repo2@example.com", role="instructor")
    with app.app_context():
        repo = QuizRepository()
        quiz_id = repo.create("Old Title", "Old", 20, False, inst.id)

        repo.update_details(quiz_id, "New Title", "New Desc", 30, True)
        repo.set_schedule(quiz_id, "2026-12-21 10:00", "2026-12-21 11:00")
        repo.set_published(quiz_id, True)

        row = repo.find_by_id(quiz_id)
        assert row["title"] == "New Title"
        assert row["description"] == "New Desc"
        assert row["duration_minutes"] == 30
        assert row["show_feedback"] == 1
        assert row["start_time"] == "2026-12-21 10:00"
        assert row["end_time"] == "2026-12-21 11:00"
        assert row["is_published"] == 1


def test_duplicate_creates_draft_copy(app, make_user):
    inst = make_user("repo3@example.com", role="instructor")
    with app.app_context():
        repo = QuizRepository()
        quiz_id = repo.create("Original", "Desc", 25, True, inst.id)
        repo.set_published(quiz_id, True)
        repo.set_schedule(quiz_id, "2026-12-21 10:00", "2026-12-21 11:00")

        db = get_db()
        q_row = db.execute("SELECT id FROM questions LIMIT 1").fetchone()
        if q_row:
            db.execute(
                "INSERT INTO quiz_questions (quiz_id, question_id, points) VALUES (?, ?, ?)",
                (quiz_id, q_row["id"], 5.0),
            )
            db.commit()

        original = repo.find_by_id(quiz_id)
        new_id = repo.duplicate(original, "Copy of Original", inst.id)
        copy = repo.find_by_id(new_id)

        assert copy is not None
        assert copy["title"] == "Copy of Original"
        assert copy["is_published"] == 0
        assert copy["start_time"] is None
        assert copy["end_time"] is None


def test_delete_removes_quiz(app, make_user):
    inst = make_user("repo4@example.com", role="instructor")
    with app.app_context():
        repo = QuizRepository()
        quiz_id = repo.create("To Delete", "Desc", 15, False, inst.id)
        assert repo.exists(quiz_id) is True

        repo.delete(quiz_id)
        assert repo.exists(quiz_id) is False
        assert repo.find_by_id(quiz_id) is None
