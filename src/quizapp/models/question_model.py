"""Question rules (validation) and the entry point for the controller.

All SQL lives in QuestionRepository; this module only calls it.
"""
from quizapp.models.repositories.question_repository import QuestionRepository

VALID_TYPES = ("mcq", "true_false")


def _repo() -> QuestionRepository:
    return QuestionRepository()


def create_question(prompt, q_type, options, correct_answer, points, tag_ids):
    return _repo().create(prompt, q_type, options, correct_answer, points, tag_ids)


def list_questions(search: str = "", q_type: str = "", tag_id=None):
    return _repo().list_questions(search, q_type, tag_id)


def get_question(question_id: int):
    return _repo().find_by_id(question_id)


def update_question(question_id, prompt, q_type, options, correct_answer, points, tag_ids):
    _repo().update(question_id, prompt, q_type, options, correct_answer, points, tag_ids)


def delete_question(question_id: int) -> str:
    return _repo().delete(question_id)


def prompt_exists(prompt: str, exclude_id=None) -> bool:
    return _repo().prompt_exists(prompt, exclude_id)


def create_tag(name: str):
    return _repo().create_tag(name)


def list_tags():
    return _repo().list_tags()


def assign_tag(question_id: int, tag_id: int) -> str:
    return _repo().assign_tag(question_id, tag_id)


def validate_question(prompt, q_type, options, correct_answer, points):
    """Return an error message for the page, or None when the question is valid."""
    if not (prompt or "").strip():
        return "The question text cannot be empty."
    if q_type not in VALID_TYPES:
        return "Question type must be MCQ or True/False."
    try:
        points = int(points)
    except (TypeError, ValueError):
        return "Points must be a whole number."
    if points <= 0:
        return "Points must be greater than 0."
    if points > 1000:
        return "Points cannot be more than 1000."
    if q_type == "mcq":
        clean = [o.strip() for o in options if o and o.strip()]
        if len(clean) < 2:
            return "A multiple-choice question needs at least 2 options."
        if correct_answer not in clean:
            return "The correct answer must be one of the options."
    elif correct_answer not in ("True", "False"):
        return "The correct answer must be True or False."
    return None