"""All SQL for the users table."""
from datetime import datetime

from quizapp.models.entities.user import User
from quizapp.models.repositories.base_repository import BaseRepository


class UserRepository(BaseRepository):
    table_name = "users"

    # ---- reads -----------------------------------------------------------
    def find_by_id(self, user_id: int) -> User | None:
        return self._to_user(self._fetch_one("SELECT * FROM users WHERE id = ?", (user_id,)))

    def find_by_login(self, identifier: str) -> User | None:
        """Find by username or email, ignoring case."""
        value = identifier.strip().lower()
        row = self._fetch_one(
            "SELECT * FROM users WHERE LOWER(username) = ? OR LOWER(email) = ?",
            (value, value),
        )
        return self._to_user(row)

    def find_by_token(self, token: str) -> User | None:
        return self._to_user(self._fetch_one("SELECT * FROM users WHERE token = ?", (token,)))

    def username_taken(self, username: str) -> bool:
        return self._fetch_one("SELECT 1 FROM users WHERE LOWER(username) = ?", (username.lower(),)) is not None

    def email_taken(self, email: str) -> bool:
        return self._fetch_one("SELECT 1 FROM users WHERE LOWER(email) = ?", (email.lower(),)) is not None

    def list_users(self, search: str = "", role: str = "") -> list[User]:
        """FR21: list accounts, optionally filtered by name/username/email and role."""
        sql = "SELECT * FROM users WHERE 1 = 1"
        params: list = []
        if search:
            like = f"%{search.strip().lower()}%"
            sql += " AND (LOWER(username) LIKE ? OR LOWER(full_name) LIKE ? OR LOWER(COALESCE(email, '')) LIKE ?)"
            params += [like, like, like]
        if role:
            sql += " AND role = ?"
            params.append(role)
        sql += " ORDER BY role, username"
        return [User.from_row(row) for row in self._fetch_all(sql, tuple(params))]

    def count_active_admins(self) -> int:
        return self._fetch_one("SELECT COUNT(*) FROM users WHERE role = 'admin' AND is_active = 1")[0]

    # ---- writes ----------------------------------------------------------
    def create(self, username: str, password_hash: str, role: str, full_name: str = "", email: str | None = None) -> User:
        user_id = self._execute(
            "INSERT INTO users (username, password_hash, role, full_name, email) VALUES (?, ?, ?, ?, ?)",
            (username, password_hash, role, full_name, email),
        )
        return self.find_by_id(user_id)

    def set_token(self, user_id: int, token: str | None) -> None:
        self._execute("UPDATE users SET token = ? WHERE id = ?", (token, user_id))

    def update_password(self, user_id: int, password_hash: str) -> None:
        self._execute("UPDATE users SET password_hash = ? WHERE id = ?", (password_hash, user_id))

    def update_role(self, user_id: int, role: str) -> None:
        self._execute("UPDATE users SET role = ? WHERE id = ?", (role, user_id))

    def set_active(self, user_id: int, active: bool) -> None:
        self._execute("UPDATE users SET is_active = ? WHERE id = ?", (1 if active else 0, user_id))

    def record_failed_login(self, user_id: int, attempts: int, locked_until: datetime | None) -> None:
        """FR25: save the new failure count and, when the limit is reached, the lock end time."""
        self._execute(
            "UPDATE users SET failed_login_attempts = ?, locked_until = ? WHERE id = ?",
            (attempts, locked_until.isoformat() if locked_until else None, user_id),
        )

    def clear_login_failures(self, user_id: int) -> None:
        self._execute("UPDATE users SET failed_login_attempts = 0, locked_until = NULL WHERE id = ?", (user_id,))

    @staticmethod
    def _to_user(row) -> User | None:
        return User.from_row(row) if row else None
