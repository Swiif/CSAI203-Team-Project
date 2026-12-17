"""FR9: the only code that runs SQL on quiz_passcodes (schema/05_quiz_access.sql)."""
from quizapp.models.entities.quiz_access import QuizAccessInfo, QuizPasscode
from quizapp.models.repositories.base_repository import BaseRepository


class QuizAccessRepository(BaseRepository):
    table_name = "quiz_passcodes"

    def find_quiz(self, quiz_id: int) -> QuizAccessInfo | None:
        row = self._fetch_one("SELECT * FROM quizzes WHERE id = ?", (quiz_id,))
        if row is None:
            return None
        columns = row.keys()
        return QuizAccessInfo(
            id=row["id"],
            title=row["title"],
            is_published=bool(row["is_published"]) if "is_published" in columns else False,
            # instructor_id is added by the quizzes module; until then any instructor may manage the quiz.
            owner_id=row["instructor_id"] if "instructor_id" in columns else None,
        )

    def find_passcode(self, quiz_id: int) -> QuizPasscode | None:
        row = self._fetch_one(
            "SELECT quiz_id, passcode_hash, updated_at FROM quiz_passcodes WHERE quiz_id = ?", (quiz_id,)
        )
        return QuizPasscode(row["quiz_id"], row["passcode_hash"], row["updated_at"]) if row else None

    def save_passcode(self, quiz_id: int, passcode_hash: str, updated_by: int, updated_at: str) -> None:
        self._execute(
            """
            INSERT INTO quiz_passcodes (quiz_id, passcode_hash, updated_at, updated_by)
            VALUES (?, ?, ?, ?)
            ON CONFLICT (quiz_id) DO UPDATE SET
                passcode_hash = excluded.passcode_hash,
                updated_at = excluded.updated_at,
                updated_by = excluded.updated_by
            """,
            (quiz_id, passcode_hash, updated_at, updated_by),
        )

    def delete_passcode(self, quiz_id: int) -> None:
        self._execute("DELETE FROM quiz_passcodes WHERE quiz_id = ?", (quiz_id,))
