"""Database access point for the whole app (Singleton pattern).

DatabaseManager has exactly one instance per Python process. Every repository
asks that one instance for its connection, so connection handling, schema
creation and demo seeding live in a single place.

The singleton keeps no app-specific state: it reads DATABASE_PATH from the
current app's config on every new connection. That keeps it compatible with
the Application Factory, where tests build many apps with different databases.
"""
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path

from flask import current_app, g
from werkzeug.security import generate_password_hash

SCHEMA_DIR = Path(__file__).resolve().parent / "schema"
DEMO_PASSWORD = "pass123"


class DatabaseManager:
    """Singleton that owns SQLite connections and schema setup."""

    _instance = None
    _lock = threading.Lock()

    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
        return cls._instance

    @classmethod
    def instance(cls) -> "DatabaseManager":
        return cls()

    def init_app(self, app) -> None:
        """Hook the manager into a Flask app: close connections, create tables, seed."""
        Path(app.config["DATABASE_PATH"]).parent.mkdir(parents=True, exist_ok=True)
        app.teardown_appcontext(self.close_connection)
        with app.app_context():
            self.create_schema()
            if app.config.get("SEED_DEMO_DATA"):
                self.seed_demo_data()

    def get_connection(self) -> sqlite3.Connection:
        """One connection per app context (request), reused by every repository."""
        if "db_conn" not in g:
            conn = sqlite3.connect(current_app.config["DATABASE_PATH"])
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA foreign_keys = ON;")
            g.db_conn = conn
        return g.db_conn

    def close_connection(self, _error=None) -> None:
        conn = g.pop("db_conn", None)
        if conn is not None:
            conn.close()

    def create_schema(self) -> None:
        """Run every schema file in order (01_users.sql, 02_questions.sql, ...)."""
        conn = self.get_connection()
        for sql_file in sorted(SCHEMA_DIR.glob("*.sql")):
            conn.executescript(sql_file.read_text(encoding="utf-8"))
        conn.commit()

    def seed_demo_data(self) -> None:
        """Create the demo accounts once, on an empty users table."""
        conn = self.get_connection()
        if conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]:
            return
        for username, role in (("instructor", "instructor"), ("student", "student")):
            conn.execute(
                "INSERT INTO users (username, password_hash, role) VALUES (?, ?, ?)",
                (username, generate_password_hash(DEMO_PASSWORD), role),
            )
        conn.commit()


# Small helpers kept for the modules that still use plain functions.
def get_db() -> sqlite3.Connection:
    return DatabaseManager.instance().get_connection()


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def parse_iso(dt_str: str):
    if not dt_str:
        return None
    try:
        dt = datetime.fromisoformat(dt_str.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError:
        return None
