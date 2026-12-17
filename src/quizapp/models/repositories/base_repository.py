"""Repository pattern: the only layer that is allowed to run SQL.

Controllers and services never see a cursor or a SQL string. They call
repository methods with plain values and get entities (or plain dicts) back.
Each table group gets one repository class that extends BaseRepository.
"""
import sqlite3

from quizapp.models.database import DatabaseManager


class BaseRepository:
    table_name: str = ""

    def __init__(self, db: DatabaseManager | None = None):
        self._db = db or DatabaseManager.instance()

    @property
    def connection(self) -> sqlite3.Connection:
        return self._db.get_connection()

    def _fetch_one(self, sql: str, params: tuple = ()) -> sqlite3.Row | None:
        return self.connection.execute(sql, params).fetchone()

    def _fetch_all(self, sql: str, params: tuple = ()) -> list[sqlite3.Row]:
        return self.connection.execute(sql, params).fetchall()

    def _execute(self, sql: str, params: tuple = ()) -> int:
        """Run one write statement, commit it, and return the new row id."""
        cursor = self.connection.execute(sql, params)
        self.connection.commit()
        return cursor.lastrowid

    def count(self) -> int:
        return self._fetch_one(f"SELECT COUNT(*) FROM {self.table_name}")[0]

    def exists(self, record_id: int) -> bool:
        return self._fetch_one(f"SELECT 1 FROM {self.table_name} WHERE id = ?", (record_id,)) is not None
