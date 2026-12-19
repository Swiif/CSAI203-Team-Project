"""Tests for SubmissionRepository and for the rule that each write is one transaction."""
import json
import sqlite3

import pytest

from quizapp.models import submission_model
from quizapp.models.database import get_db
from quizapp.models.repositories.submission_repository import SubmissionRepository

NOW = "2026-12-18T10:00:00+00:00"


@pytest.fixture
def quiz(app, make_user, find_user):
    """One published quiz with two questions, and the ids of two students."""
    make_user("teacher", role="instructor")
    make_user("mona", role="student", full_name="Mona Adel")
    make_user("ali", role="student")
    with app.app_context():
        db = get_db()
        quiz_id = db.execute(
            "INSERT INTO quizzes (title, instructor_id, is_published, duration_minutes) VALUES ('Quiz', ?, 1, 30)",
            (find_user("teacher").id,),
        ).lastrowid
        questions = []
        for prompt, points in (("First?", 2), ("Second?", 3)):
            question_id = db.execute(
                "INSERT INTO questions (prompt, q_type, options_json, correct_answer, points, created_at)"
                " VALUES (?, 'mcq', '[\"a\", \"b\"]', 'a', 1, ?)",
                (prompt, NOW),
            ).lastrowid
            db.execute("INSERT INTO quiz_questions VALUES (?, ?, ?)", (quiz_id, question_id, points))
            questions.append(question_id)
        db.commit()
    return {"id": quiz_id, "questions": questions, "mona": find_user("mona").id, "ali": find_user("ali").id}


@pytest.fixture
def repo(app, quiz):
    with app.app_context():
        yield SubmissionRepository()


def submit(repo, attempt_id, score=2.0):
    return repo.submit(attempt_id, '{"1": "a"}', '{"1": 2.0}', score, 5.0, NOW, False, False)


def saved_in_file(app, attempt_id):
    """Read the attempt through a second connection: it only sees committed data."""
    with sqlite3.connect(app.config["DATABASE_PATH"]) as other:
        other.row_factory = sqlite3.Row
        return dict(other.execute("SELECT * FROM attempts WHERE id = ?", (attempt_id,)).fetchone())


def test_quiz_and_questions_are_read_with_the_points_of_the_quiz(repo, quiz):
    assert repo.find_quiz(quiz["id"])["title"] == "Quiz"
    assert repo.find_quiz(9999) is None
    assert [row["points"] for row in repo.questions_of(quiz["id"])] == [2, 3]


def test_starting_twice_keeps_one_attempt(repo, quiz):
    first = repo.start_attempt(quiz["id"], quiz["mona"], NOW)
    second = repo.start_attempt(quiz["id"], quiz["mona"], "2026-12-18T11:00:00+00:00")
    assert second["id"] == first["id"]
    assert second["started_at"] == NOW
    assert repo.count() == 1


def test_each_student_only_sees_their_own_attempt(repo, quiz):
    attempt = repo.start_attempt(quiz["id"], quiz["mona"], NOW)
    assert repo.published_quizzes_for(quiz["mona"])[0]["attempt_id"] == attempt["id"]
    assert repo.published_quizzes_for(quiz["ali"])[0]["attempt_id"] is None
    assert submit(repo, attempt["id"])
    assert len(repo.submitted_attempts_of(quiz["mona"])) == 1
    assert repo.submitted_attempts_of(quiz["ali"]) == []


def test_saving_one_answer_keeps_the_other_answers(app, repo, quiz):
    attempt_id = repo.start_attempt(quiz["id"], quiz["mona"], NOW)["id"]
    q1, q2 = quiz["questions"]
    assert repo.save_answer(attempt_id, q1, "a")
    assert repo.save_answer(attempt_id, q2, "b")
    assert json.loads(saved_in_file(app, attempt_id)["answers_json"]) == {str(q1): "a", str(q2): "b"}


def test_submit_saves_everything_once(app, repo, quiz):
    attempt_id = repo.start_attempt(quiz["id"], quiz["mona"], NOW)["id"]
    assert submit(repo, attempt_id) is True
    assert submit(repo, attempt_id, score=5.0) is False  # the second submit changes nothing
    assert repo.save_answer(attempt_id, quiz["questions"][0], "b") is False
    row = saved_in_file(app, attempt_id)
    assert (row["is_submitted"], row["score"], row["max_score"], row["submitted_at"]) == (1, 2.0, 5.0, NOW)
    assert json.loads(row["answers_json"]) == {"1": "a"}


def test_failed_write_is_rolled_back(app, repo, quiz):
    """A write that breaks a rule of the database leaves no half-saved data behind."""
    attempt_id = repo.start_attempt(quiz["id"], quiz["mona"], NOW)["id"]
    with pytest.raises(sqlite3.IntegrityError):
        repo.submit(attempt_id, None, "{}", 1.0, 5.0, NOW, False, False)  # answers must not be NULL
    assert repo.connection.in_transaction is False
    row = saved_in_file(app, attempt_id)
    assert (row["is_submitted"], row["score"]) == (0, None)


def test_marks_and_total_are_saved_together(app, repo, quiz):
    attempt_id = repo.start_attempt(quiz["id"], quiz["mona"], NOW)["id"]
    submit(repo, attempt_id)
    repo.save_marks(attempt_id, '{"1": 1.5}', 1.5)
    row = saved_in_file(app, attempt_id)
    assert (row["marks_json"], row["score"]) == ('{"1": 1.5}', 1.5)
    assert repo.find_attempt_for_grading(attempt_id)["student_name"] == "Mona Adel"
    assert repo.find_attempt_for_grading(9999) is None


def test_policy_can_be_saved_and_changed(repo, quiz):
    assert repo.find_policy(quiz["id"]) is None
    repo.save_policy(quiz["id"], "negative")
    repo.save_policy(quiz["id"], "standard")
    assert repo.find_policy(quiz["id"]) == "standard"
    assert repo.has_submissions(quiz["id"]) is False


def test_lost_race_is_reported_as_already_submitted(app, repo, quiz, monkeypatch):
    """Two submits at the same moment: the slower one gets an error and saves nothing."""
    attempt_id = repo.start_attempt(quiz["id"], quiz["mona"], NOW)["id"]
    real = submission_model.grading.grade_submission

    def grade_while_the_other_submit_wins(*args, **kwargs):
        submit(repo, attempt_id)
        return real(*args, **kwargs)

    monkeypatch.setattr(submission_model.grading, "grade_submission", grade_while_the_other_submit_wins)
    with pytest.raises(submission_model.AlreadySubmitted):
        submission_model.submit_attempt(attempt_id, quiz["mona"], {}, False)
    assert saved_in_file(app, attempt_id)["score"] == 2.0


def test_submission_model_contains_no_sql():
    source = open(submission_model.__file__, encoding="utf-8").read()
    for word in ("SELECT ", "INSERT ", "UPDATE ", "get_db", ".execute("):
        assert word not in source
