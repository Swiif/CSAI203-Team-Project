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
            "SELECT COUNT(*) FROM attempts WHERE quiz_id = ? AND is_submitted = 1",
            (quiz_id,),
        )
        return int(row[0]) if row else 0

    def count_attempts(self, quiz_id: int) -> int:
        row = self._fetch_one(
            "SELECT COUNT(*) FROM attempts WHERE quiz_id = ?", (quiz_id,)
        )
        return int(row[0]) if row else 0

    def count_questions(self, quiz_id: int) -> int:
        row = self._fetch_one(
            "SELECT COUNT(*) FROM quiz_questions WHERE quiz_id = ?", (quiz_id,)
        )
        return int(row[0]) if row else 0

    def list_for_user(
        self, instructor_id: int | None, status: str = "all"
    ) -> list[dict]:
        sql = """
            SELECT q.*,
                   (SELECT COUNT(*) FROM quiz_questions qq WHERE qq.quiz_id = q.id) AS question_count,
                   (SELECT COUNT(*) FROM attempts a WHERE a.quiz_id = q.id AND a.is_submitted = 1) AS submission_count
            FROM quizzes q
        """
        where, params = [], []
        if instructor_id is not None:
            where.append("q.instructor_id = ?")
            params.append(instructor_id)
        if status == "draft":
            where.append("q.is_published = 0")
        elif status == "published":
            where.append("q.is_published = 1")
        if where:
            sql += " WHERE " + " AND ".join(where)
        sql += " ORDER BY q.id DESC"
        return [dict(row) for row in self._fetch_all(sql, tuple(params))]

    def bank_with_selection(self, quiz_id: int) -> list[dict]:
        rows = self._fetch_all(
            """SELECT q.id, q.prompt, q.q_type, q.points AS default_points, qq.points AS quiz_points
               FROM questions q
               LEFT JOIN quiz_questions qq ON qq.question_id = q.id AND qq.quiz_id = ?
               ORDER BY q.id""",
            (quiz_id,),
        )
        return [dict(row) for row in rows]

    def known_question_ids(self) -> set[int]:
        return {row[0] for row in self._fetch_all("SELECT id FROM questions")}

    def recalculate_total_points(
        self, quiz_id: int, conn: sqlite3.Connection | None = None
    ) -> int:
        db = conn or self.connection
        row = db.execute(
            "SELECT COALESCE(SUM(points), 0) FROM quiz_questions WHERE quiz_id = ?",
            (quiz_id,),
        ).fetchone()
        total = row[0] if row else 0
        db.execute(
            "UPDATE quizzes SET total_points = ? WHERE id = ?",
            (total, quiz_id),
        )
        if conn is None:
            db.commit()
        return total

    def save_questions(self, quiz_id: int, cleaned: dict[int, int]) -> int:
        """Replace all quiz questions in a single transaction (all or nothing)."""
        db = self.connection
        try:
            db.execute("DELETE FROM quiz_questions WHERE quiz_id = ?", (quiz_id,))
            db.executemany(
                "INSERT INTO quiz_questions (quiz_id, question_id, points) VALUES (?, ?, ?)",
                [(quiz_id, q_id, pts) for q_id, pts in cleaned.items()],
            )
            total = self.recalculate_total_points(quiz_id, conn=db)
            db.commit()
            return total
        except sqlite3.Error:
            db.rollback()
            raise

    def summary_stats(self, quiz_id: int) -> sqlite3.Row | None:
        return self._fetch_one(
            """SELECT COUNT(*) AS n, AVG(COALESCE(score, 0)) AS average,
                      MAX(COALESCE(score, 0)) AS highest, MIN(COALESCE(score, 0)) AS lowest
               FROM attempts WHERE quiz_id = ? AND is_submitted = 1""",
            (quiz_id,),
        )

    def summary_rows(self, quiz_id: int, search: str = "") -> list[sqlite3.Row]:
        sql = """SELECT a.id AS attempt_id, u.username, u.full_name, a.score, a.max_score,
                        a.submitted_at, a.is_late
                 FROM attempts a JOIN users u ON u.id = a.student_id
                 WHERE a.quiz_id = ? AND a.is_submitted = 1"""
        params: list = [quiz_id]
        search = (search or "").strip()
        if search:
            escaped = search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            like = f"%{escaped}%"
            sql += " AND (u.full_name LIKE ? ESCAPE '\\' OR u.username LIKE ? ESCAPE '\\')"
            params += [like, like]
        sql += " ORDER BY u.full_name, u.username"
        return self._fetch_all(sql, tuple(params))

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
            self.recalculate_total_points(new_quiz_id, conn=db)
            db.commit()
            return new_quiz_id
        except Exception:
            db.rollback()
            raise
