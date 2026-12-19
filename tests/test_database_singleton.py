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


def test_seeding_skips_a_demo_account_whose_email_is_taken(app):
    """Start-up must not crash if a demo account's email already belongs to someone else."""
    with app.app_context():
        db = DatabaseManager.instance()
        conn = db.get_connection()
        conn.execute("DELETE FROM users WHERE username = 'admin'")
        conn.execute("UPDATE users SET email = 'admin@quizapp.local' WHERE username = 'student'")
        conn.commit()

        db.seed_demo_data()

        assert conn.execute("SELECT COUNT(*) FROM users WHERE username = 'admin'").fetchone()[0] == 0


def test_an_older_database_gets_the_marks_column(app):
    """Databases created before marks_json existed must keep working after an update."""
    with app.app_context():
        conn = get_db()
        conn.execute("ALTER TABLE attempts DROP COLUMN marks_json")
        conn.commit()

        DatabaseManager.instance().create_schema()

        columns = {row["name"] for row in conn.execute("PRAGMA table_info(attempts)")}
    assert "marks_json" in columns
