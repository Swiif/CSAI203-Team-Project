"""Load sample data: the demo accounts, 15 tagged questions and one open quiz.

    python deployment/seed_demo.py

It uses the same database as the app (DATABASE_PATH) and the app's own models,
so the data always fits the current schema. Running it twice adds nothing new.
"""
import json
import os
import sys
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from quizapp import create_app  # noqa: E402
from quizapp.models import question_model, quiz_model  # noqa: E402
from quizapp.models.database import DatabaseManager, get_db, now_utc  # noqa: E402

QUESTIONS_FILE = Path(__file__).with_name("sample_questions.json")
QUIZ_TITLE = "CSAI 203 Practice Quiz"
QUIZ_SIZE = 5


def _tag_ids(names: list[str]) -> list[int]:
    for name in names:
        question_model.create_tag(name)  # does nothing if the tag exists
    ids = {tag["name"].lower(): tag["id"] for tag in question_model.list_tags()}
    return [ids[name.lower()] for name in names]


def _seed_questions() -> int:
    added = 0
    for item in json.loads(QUESTIONS_FILE.read_text(encoding="utf-8")):
        if question_model.prompt_exists(item["prompt"]):
            continue
        question_model.create_question(
            item["prompt"], item["type"], item["options"], item["answer"], item["points"], _tag_ids(item["tags"])
        )
        added += 1
    return added


def _seed_quiz() -> bool:
    db = get_db()
    if db.execute("SELECT 1 FROM quizzes WHERE title = ?", (QUIZ_TITLE,)).fetchone():
        return False
    instructor = dict(db.execute("SELECT * FROM users WHERE username = 'instructor'").fetchone())
    quiz_id = quiz_model.create_quiz(instructor, QUIZ_TITLE, "Sample quiz, open for 30 days.", "15", True)
    questions = db.execute("SELECT id, points FROM questions ORDER BY id LIMIT ?", (QUIZ_SIZE,)).fetchall()
    quiz_model.set_questions(instructor, quiz_id, {row["id"]: row["points"] for row in questions})
    now = now_utc()
    quiz_model.set_schedule(
        instructor,
        quiz_id,
        (now - timedelta(hours=1)).strftime(quiz_model.DT_FORMAT),
        (now + timedelta(days=30)).strftime(quiz_model.DT_FORMAT),
    )
    quiz_model.set_published(instructor, quiz_id, True)
    return True


def seed(app) -> tuple[int, bool]:
    """Return (number of questions added, whether the quiz was created)."""
    with app.app_context():
        DatabaseManager.instance().seed_demo_data()
        return _seed_questions(), _seed_quiz()


if __name__ == "__main__":
    questions, quiz = seed(create_app(os.environ.get("FLASK_CONFIG", "development")))
    print(f"Added {questions} questions and {1 if quiz else 0} quiz.")
