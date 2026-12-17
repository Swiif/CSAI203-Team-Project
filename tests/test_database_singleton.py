"""Bonus 1D: DatabaseManager is a Singleton."""
from flask import g

from quizapp.models.database import DatabaseManager, get_db


def test_database_manager_is_a_singleton():
    assert DatabaseManager() is DatabaseManager()
    assert DatabaseManager.instance() is DatabaseManager()


def test_one_connection_is_reused_inside_a_request(app):
    with app.app_context():
        first = DatabaseManager.instance().get_connection()
        assert get_db() is first


def test_connection_is_closed_when_the_request_ends(app):
    with app.app_context():
        DatabaseManager.instance().get_connection()
        assert "db_conn" in g
    with app.app_context():
        assert "db_conn" not in g


def test_schema_files_create_every_table(app):
    with app.app_context():
        tables = {row["name"] for row in get_db().execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"users", "questions", "tags", "question_tags", "quizzes", "quiz_questions", "attempts"} <= tables


def test_demo_accounts_are_seeded_once(app):
    manager = DatabaseManager.instance()
    with app.app_context():
        manager.seed_demo_data()
        usernames = [row["username"] for row in get_db().execute("SELECT username FROM users ORDER BY username")]
    assert usernames == ["admin", "instructor", "student"]
