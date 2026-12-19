"""All SQL for questions and tags (Repository pattern)."""
import json
import sqlite3

from quizapp.models.database import now_utc
from quizapp.models.repositories.base_repository import BaseRepository


class QuestionRepository(BaseRepository):
    table_name = "questions"

    # ---- reads -----------------------------------------------------------
    def find_by_id(self, question_id: int) -> dict | None:
        row = self._fetch_one("SELECT * FROM questions WHERE id = ?", (question_id,))
        return self._to_dict(row) if row else None

    def list_questions(self, search: str = "", q_type: str = "", tag_id=None) -> list[dict]:
        """Newest first, optionally filtered by keyword, type and tag."""
        sql = "SELECT * FROM questions WHERE 1 = 1"
        params: list = []
        if search:
            sql += " AND instr(LOWER(prompt), ?) > 0"
            params.append(search.strip().lower())
        if q_type:
            sql += " AND q_type = ?"
            params.append(q_type)
        if tag_id:
            sql += " AND id IN (SELECT question_id FROM question_tags WHERE tag_id = ?)"
            params.append(tag_id)
        sql += " ORDER BY id DESC"
        return [self._to_dict(row) for row in self._fetch_all(sql, tuple(params))]

    def prompt_exists(self, prompt: str, exclude_id=None) -> bool:
        row = self._fetch_one(
            "SELECT id FROM questions WHERE LOWER(TRIM(prompt)) = LOWER(?) AND id != ?",
            (prompt.strip(), exclude_id or 0),
        )
        return row is not None

    def list_tags(self) -> list[dict]:
        return [dict(r) for r in self._fetch_all("SELECT id, name FROM tags ORDER BY name")]

    # ---- writes ----------------------------------------------------------
    def create(self, prompt: str, q_type: str, options: list, correct_answer: str,
               points: int, tag_ids: list) -> dict:
        cur = self.connection.execute(
            "INSERT INTO questions (prompt, q_type, options_json, correct_answer, points, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (prompt, q_type, json.dumps(options), correct_answer, points, now_utc().isoformat()),
        )
        question_id = cur.lastrowid
        self._attach_tags(question_id, tag_ids)
        self.connection.commit()
        return {"id": question_id, "prompt": prompt, "q_type": q_type, "points": points}

    def update(self, question_id: int, prompt: str, q_type: str, options: list,
               correct_answer: str, points: int, tag_ids: list) -> None:
        self.connection.execute(
            "UPDATE questions SET prompt = ?, q_type = ?, options_json = ?, "
            "correct_answer = ?, points = ? WHERE id = ?",
            (prompt, q_type, json.dumps(options), correct_answer, points, question_id),
        )
        self.connection.execute("DELETE FROM question_tags WHERE question_id = ?", (question_id,))
        self._attach_tags(question_id, tag_ids)
        self.connection.commit()

    def delete(self, question_id: int) -> str:
        """Return 'not_found', 'attached' (used in a quiz) or 'deleted'."""
        if not self.exists(question_id):
            return "not_found"
        if self._fetch_one("SELECT 1 FROM quiz_questions WHERE question_id = ?", (question_id,)):
            return "attached"
        self.connection.execute("DELETE FROM questions WHERE id = ?", (question_id,))
        self.connection.commit()
        return "deleted"

    def create_tag(self, name: str) -> dict | None:
        """Return the new tag, or None if the name already exists."""
        if self._fetch_one(
                   "SELECT 1 FROM tags WHERE LOWER(TRIM(name)) = LOWER(?)", (name.strip(),)
        ):
                    return None
        try:
            tag_id = self._execute("INSERT INTO tags (name) VALUES (?)", (name,))
        except sqlite3.IntegrityError:
            return None
        return {"id": tag_id, "name": name}

    def assign_tag(self, question_id: int, tag_id: int) -> str:
        if not self.exists(question_id):
            return "question_not_found"
        if self._fetch_one("SELECT 1 FROM tags WHERE id = ?", (tag_id,)) is None:
            return "tag_not_found"
        self._attach_tags(question_id, [tag_id])
        self.connection.commit()
        return "ok"

    # ---- helpers ---------------------------------------------------------
    def _attach_tags(self, question_id: int, tag_ids: list) -> None:
        """Link the tags that exist; unknown tag ids are ignored."""
        for tag_id in tag_ids:
            self.connection.execute(
                "INSERT OR IGNORE INTO question_tags (question_id, tag_id) "
                "SELECT ?, id FROM tags WHERE id = ?",
                (question_id, tag_id),
            )

    def _tags_of(self, question_id: int) -> list[dict]:
        rows = self._fetch_all(
            "SELECT t.id, t.name FROM tags t JOIN question_tags qt ON t.id = qt.tag_id "
            "WHERE qt.question_id = ?",
            (question_id,),
        )
        return [dict(r) for r in rows]

    def _to_dict(self, row) -> dict:
        return {
            "id": row["id"],
            "prompt": row["prompt"],
            "q_type": row["q_type"],
            "options": json.loads(row["options_json"] or "[]"),
            "correct_answer": row["correct_answer"],
            "points": row["points"],
            "tags": self._tags_of(row["id"]),
        }