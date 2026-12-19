"""Repository for quiz persistence (Repository Pattern)."""

import sqlite3

from quizapp.models.repositories.base_repository import BaseRepository


class QuizRepository(BaseRepository):
    """Encapsulates all direct SQL access for the quizzes table."""

    table_name = "quizzes"

    def find_by_id(self, quiz_id: int) -> sqlite3.Row | None:
        return self._fetch_one("SELECT * FROM quizzes WHERE id = ?", (quiz_id,))

    def count_submissions(self, quiz_id: int) -> int:
        row = self._fetch_one(
            "SELECT COUNT(*) FROM submissions WHERE quiz_id = ?", (quiz_id,)
        )
        return int(row[0]) if row else 0

    def count_attempts(self, quiz_id: int) -> int:
        row = self._fetch_one(
            "SELECT COUNT(*) FROM attempts WHERE quiz_id = ?", (quiz_id,)
        )
        return int(row[0]) if row else 0

    def create(
        self,
        title: str,
        description: str,
        duration_minutes: int,
        show_feedback: bool,
        instructor_id: int,
    ) -> int:
        return self._execute(
            """INSERT INTO quizzes
               (title, description, duration_minutes, show_feedback, instructor_id, is_published)
               VALUES (?, ?, ?, ?, ?, 0)""",
            (title, description, duration_minutes, int(show_feedback), instructor_id),
        )

    def update_details(
        self,
        quiz_id: int,
        title: str,
        description: str,
        duration_minutes: int,
        show_feedback: bool,
    ) -> None:
        self._execute(
            """UPDATE quizzes
               SET title = ?, description = ?, duration_minutes = ?, show_feedback = ?
               WHERE id = ?""",
            (title, description, duration_minutes, int(show_feedback), quiz_id),
        )

    def set_schedule(
        self, quiz_id: int, start_time: str | None, end_time: str | None
    ) -> None:
        self._execute(
            "UPDATE quizzes SET start_time = ?, end_time = ? WHERE id = ?",
            (start_time, end_time, quiz_id),
        )

    def set_published(self, quiz_id: int, is_published: bool) -> None:
        self._execute(
            "UPDATE quizzes SET is_published = ? WHERE id = ?",
            (int(is_published), quiz_id),
        )

    def delete(self, quiz_id: int) -> None:
        self._execute("DELETE FROM quizzes WHERE id = ?", (quiz_id,))

    def duplicate(self, original: sqlite3.Row, new_title: str, owner_id: int) -> int:
        db = self.connection
        try:
            cursor = db.execute(
                """INSERT INTO quizzes
                   (title, description, duration_minutes, show_feedback,
                    instructor_id, is_published, start_time, end_time)
                   VALUES (?, ?, ?, ?, ?, 0, NULL, NULL)""",
                (
                    new_title,
                    original["description"],
                    original["duration_minutes"],
                    original["show_feedback"],
                    owner_id,
                ),
            )
            new_quiz_id = cursor.lastrowid
            db.execute(
                """INSERT INTO quiz_questions (quiz_id, question_id, points)
                   SELECT ?, question_id, points
                   FROM quiz_questions
                   WHERE quiz_id = ?""",
                (new_quiz_id, original["id"]),
            )
            row = db.execute(
                "SELECT COALESCE(SUM(points), 0) FROM quiz_questions WHERE quiz_id = ?",
                (new_quiz_id,),
            ).fetchone()
            db.execute(
                "UPDATE quizzes SET total_points = ? WHERE id = ?",
                (row[0], new_quiz_id),
            )
            db.commit()
            return new_quiz_id
        except Exception:
            db.rollback()
            raise
