"""All SQL for taking, submitting and grading quizzes (Repository pattern).

Each method that writes is one transaction. The rules (deadlines, one attempt
per student, valid marks) stay in models/submission_model.py.
"""
from quizapp.models.repositories.base_repository import BaseRepository


class SubmissionRepository(BaseRepository):
    table_name = "attempts"

    def _write(self, sql: str, params: tuple) -> int:
        """Run one write in its own transaction and return how many rows changed."""
        with self.connection as db:  # commits, or rolls back if the write fails
            return db.execute(sql, params).rowcount

    # ---- quizzes and their questions (read only) ----
    def find_quiz(self, quiz_id: int) -> dict | None:
        row = self._fetch_one(
            """SELECT id, title, description, start_time, end_time, is_published,
                      total_points, instructor_id, duration_minutes, show_feedback
                 FROM quizzes WHERE id = ?""",
            (quiz_id,),
        )
        return dict(row) if row else None

    def questions_of(self, quiz_id: int) -> list[dict]:
        """Quiz questions WITH the answer key and the points they have in this quiz."""
        rows = self._fetch_all(
            """SELECT q.id, q.prompt, q.q_type, q.options_json, q.correct_answer,
                      COALESCE(qq.points, q.points) AS points
                 FROM quiz_questions qq
                 JOIN questions q ON q.id = qq.question_id
                WHERE qq.quiz_id = ?
                ORDER BY qq.question_id""",
            (quiz_id,),
        )
        return [dict(row) for row in rows]

    def published_quizzes_for(self, student_id: int) -> list[dict]:
        """Every published quiz, with this student's attempt if there is one."""
        rows = self._fetch_all(
            """SELECT q.id, q.title, q.start_time, q.end_time, q.duration_minutes,
                      a.id AS attempt_id, a.is_submitted
                 FROM quizzes q
                 LEFT JOIN attempts a ON a.quiz_id = q.id AND a.student_id = ?
                WHERE q.is_published = 1
                ORDER BY q.end_time, q.id""",
            (student_id,),
        )
        return [dict(row) for row in rows]

    # ---- grading policy (FR24) ----
    def find_policy(self, quiz_id: int) -> str | None:
        row = self._fetch_one("SELECT policy FROM quiz_grading WHERE quiz_id = ?", (quiz_id,))
        return str(row["policy"]) if row else None

    def save_policy(self, quiz_id: int, policy: str) -> None:
        self._write(
            """INSERT INTO quiz_grading (quiz_id, policy) VALUES (?, ?)
               ON CONFLICT(quiz_id) DO UPDATE SET policy = excluded.policy""",
            (quiz_id, policy),
        )

    # ---- attempts: reading ----
    def has_submissions(self, quiz_id: int) -> bool:
        row = self._fetch_one(
            "SELECT 1 FROM attempts WHERE quiz_id = ? AND is_submitted = 1 LIMIT 1", (quiz_id,)
        )
        return row is not None

    def find_attempt(self, attempt_id: int) -> dict | None:
        row = self._fetch_one("SELECT * FROM attempts WHERE id = ?", (attempt_id,))
        return dict(row) if row else None

    def find_student_attempt(self, quiz_id: int, student_id: int) -> dict | None:
        row = self._fetch_one(
            "SELECT * FROM attempts WHERE quiz_id = ? AND student_id = ?", (quiz_id, student_id)
        )
        return dict(row) if row else None

    def submitted_attempts_of(self, student_id: int) -> list[dict]:
        """Submitted attempts of one student, newest first."""
        rows = self._fetch_all(
            """SELECT a.id, a.quiz_id, q.title, a.score, a.max_score, a.is_late,
                      a.auto_submitted, a.submitted_at
                 FROM attempts a JOIN quizzes q ON q.id = a.quiz_id
                WHERE a.student_id = ? AND a.is_submitted = 1
                ORDER BY a.submitted_at DESC""",
            (student_id,),
        )
        return [dict(row) for row in rows]

    def find_attempt_for_grading(self, attempt_id: int) -> dict | None:
        """One attempt with the names of the student and the quiz."""
        row = self._fetch_one(
            """SELECT a.*, u.full_name AS student_name, u.username AS student_username,
                      q.title AS quiz_title
                 FROM attempts a
                 JOIN users u ON u.id = a.student_id
                 JOIN quizzes q ON q.id = a.quiz_id
                WHERE a.id = ?""",
            (attempt_id,),
        )
        return dict(row) if row else None

    # ---- attempts: writing ----
    def start_attempt(self, quiz_id: int, student_id: int, started_at: str) -> dict:
        """Create the attempt. OR IGNORE: a parallel double click cannot create a second one."""
        self._write(
            "INSERT OR IGNORE INTO attempts (quiz_id, student_id, started_at) VALUES (?, ?, ?)",
            (quiz_id, student_id, started_at),
        )
        return self.find_student_attempt(quiz_id, student_id)

    def save_answer(self, attempt_id: int, question_id: int, answer: str) -> bool:
        """Save one answer in one statement, so parallel saves cannot overwrite each other.

        False means the attempt was already submitted and nothing was saved.
        """
        changed = self._write(
            """UPDATE attempts SET answers_json = json_set(answers_json, ?, ?)
                WHERE id = ? AND is_submitted = 0""",
            (f'$."{question_id}"', answer, attempt_id),
        )
        return changed == 1

    def submit(
        self,
        attempt_id: int,
        answers_json: str,
        marks_json: str,
        score: float,
        max_score: float,
        submitted_at: str,
        is_late: bool,
        auto_submitted: bool,
    ) -> bool:
        """Save answers, marks, score and flags together: all or nothing.

        False means a parallel submit was faster and nothing was saved.
        """
        changed = self._write(
            """UPDATE attempts
                  SET answers_json = ?, marks_json = ?, score = ?, max_score = ?,
                      is_submitted = 1, submitted_at = ?, is_late = ?, auto_submitted = ?
                WHERE id = ? AND is_submitted = 0""",
            (
                answers_json,
                marks_json,
                score,
                max_score,
                submitted_at,
                int(is_late),
                int(auto_submitted),
                attempt_id,
            ),
        )
        return changed == 1

    def save_marks(self, attempt_id: int, marks_json: str, score: float) -> None:
        """Save the new marks and the new total together."""
        self._write(
            "UPDATE attempts SET marks_json = ?, score = ? WHERE id = ?",
            (marks_json, score, attempt_id),
        )
