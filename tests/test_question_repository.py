"""Tests for QuestionRepository, called directly (no web pages)."""
from quizapp.models.repositories.question_repository import QuestionRepository


def make_question(repo, prompt="What is Flask?", tag_ids=None):
    return repo.create(prompt, "mcq", ["A web framework", "A database"],
                       "A web framework", 2, tag_ids or [])


def test_assign_tag_links_a_question_and_a_tag(app):
    with app.app_context():
        repo = QuestionRepository()
        question = make_question(repo)
        tag = repo.create_tag("Python")
        assert repo.assign_tag(question["id"], tag["id"]) == "ok"
        assert repo.find_by_id(question["id"])["tags"] == [tag]


def test_assign_tag_refuses_unknown_ids(app):
    with app.app_context():
        repo = QuestionRepository()
        question = make_question(repo)
        assert repo.assign_tag(999, 1) == "question_not_found"
        assert repo.assign_tag(question["id"], 999) == "tag_not_found"


def test_delete_unknown_question_returns_not_found(app):
    with app.app_context():
        assert QuestionRepository().delete(999) == "not_found"
        