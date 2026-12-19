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

# Columns added after a table was first released. CREATE TABLE IF NOT EXISTS
# does not touch an existing table, so older local databases get them here.
# Format: {table: {column: "SQL type and default"}}
COLUMN_MIGRATIONS = {
    "users": {
        "email": "TEXT",
        "full_name": "TEXT NOT NULL DEFAULT ''",
        "is_active": "INTEGER NOT NULL DEFAULT 1",
        "failed_login_attempts": "INTEGER NOT NULL DEFAULT 0",
        "locked_until": "TEXT",
        "created_at": "TEXT",
    },
    "attempts": {
        "marks_json": "TEXT NOT NULL DEFAULT '{}'",
    },
}

DEMO_ACCOUNTS = (
    # username, role, full name, email
    ("admin", "admin", "System Admin", "admin@quizapp.local"),
    ("instructor", "instructor", "Demo Instructor", "instructor@quizapp.local"),
    ("student", "student", "Demo Student", "student@quizapp.local"),
)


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
        self._add_missing_columns(conn)
        conn.commit()

    @staticmethod
    def _add_missing_columns(conn: sqlite3.Connection) -> None:
        for table, columns in COLUMN_MIGRATIONS.items():
            existing = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})")}
            for column, definition in columns.items():
                if column not in existing:
                    try:
                        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")
                    except sqlite3.OperationalError as error:
                        # Another worker process added it a moment ago.
                        if "duplicate column" not in str(error):
                            raise

    def seed_demo_data(self) -> None:
        """Create any missing demo account (admin, instructor, student).

        INSERT OR IGNORE keeps start-up safe when several server workers seed the
        same new database at once, or when a demo email is already taken.
        """
        conn = self.get_connection()
        for username, role, full_name, email in DEMO_ACCOUNTS:
            if conn.execute("SELECT 1 FROM users WHERE username = ?", (username,)).fetchone():
                continue
            conn.execute(
                "INSERT OR IGNORE INTO users (username, password_hash, role, full_name, email) VALUES (?, ?, ?, ?, ?)",
                (username, hash_password(DEMO_PASSWORD), role, full_name, email),
            )
        conn.commit()


def hash_password(password: str) -> str:
    """Hash with the method set in the app config (slow scrypt, fast in tests)."""
    return generate_password_hash(password, method=current_app.config["PASSWORD_HASH_METHOD"])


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
