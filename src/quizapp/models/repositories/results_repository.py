"""All SQL for the result pages (Repository pattern)."""
from quizapp.models.repositories.base_repository import BaseRepository


class ResultsRepository(BaseRepository):
    table_name = "attempts"

    def submitted_attempts_of(self, student_id: int) -> list[dict]:
        """Submitted attempts of one student, newest first (gradebook rows)."""
        rows = self._fetch_all(
            """
            SELECT a.id AS attempt_id, q.title, a.submitted_at, a.score, a.max_score
            FROM attempts a
            JOIN quizzes q ON q.id = a.quiz_id
            WHERE a.student_id = ? AND a.is_submitted = 1
            ORDER BY a.submitted_at DESC
            """,
            (student_id,),
        )
        return [dict(row) for row in rows]

    def find_submitted_attempt(self, attempt_id: int, student_id: int) -> dict | None:
        """One submitted attempt of this student with its quiz title and feedback switch."""
        row = self._fetch_one(
            """
            SELECT a.id AS attempt_id, a.quiz_id, q.title, q.show_feedback,
                   a.started_at, a.submitted_at, a.is_late, a.score, a.max_score,
                   a.answers_json, a.marks_json
            FROM attempts a
            JOIN quizzes q ON q.id = a.quiz_id
            WHERE a.id = ? AND a.student_id = ? AND a.is_submitted = 1
            """,
            (attempt_id, student_id),
        )
        return dict(row) if row else None

    def quiz_questions(self, quiz_id: int) -> list[dict]:
        """The questions of a quiz with the points they have in that quiz."""
        rows = self._fetch_all(
            """
            SELECT qq.question_id, q.prompt, q.correct_answer, qq.points
            FROM quiz_questions qq
            JOIN questions q ON q.id = qq.question_id
            WHERE qq.quiz_id = ?
            ORDER BY qq.question_id
            """,
            (quiz_id,),
        )
        return [dict(row) for row in rows]