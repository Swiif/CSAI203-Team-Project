"""Grading engine (FR13, FR24) and mark validation (FR14).

Pure functions: no database, no HTTP, no clock. MCQ and True/False questions
are graded by comparing the chosen text with ``correct_answer``, ignoring case
and leading/trailing spaces, using the selected grading strategy.
"""
from __future__ import annotations

import math
from typing import Iterable, Mapping, NamedTuple

from .grading_strategies import get_strategy


class InvalidMarkError(ValueError):
    """A mark entered by an instructor is not numeric or out of range."""


class GradeResult(NamedTuple):
    marks: dict[str, float]  # {"<question_id>": marks awarded}  -> marks_json
    score: float
    max_score: float


def normalize_answer(value: object) -> str:
    """Case-insensitive, whitespace-trimmed form used for comparisons."""
    return "" if value is None else str(value).strip().lower()


def calculate_total(marks: Mapping[str, float]) -> float:
    """Sum of all per-question marks, never below 0."""
    return max(0.0, float(sum(marks.values())))


def grade_submission(
    questions: Iterable[Mapping[str, object]],
    answers: Mapping[object, object],
    policy: str | None = "standard",
) -> GradeResult:
    """Grade every question of the quiz (not only the answered ones).

    ``questions`` items need ``id``, ``correct_answer`` and ``points``.
    ``answers`` maps question id (int or str) -> chosen text. Answers for
    questions that are not in ``questions`` are ignored.
    Without a ``policy``, defaults to ``"standard"``.
    """
    strategy = get_strategy(policy)
    chosen = {str(key): value for key, value in answers.items()}
    marks: dict[str, float] = {}
    max_score = 0.0
    for question in questions:
        question_id = str(question["id"])
        points = float(question["points"])  # type: ignore[arg-type]
        max_score += points
        selected = normalize_answer(chosen.get(question_id))
        correct = normalize_answer(question["correct_answer"])
        marks[question_id] = round(strategy.score_question(selected, correct, points), 2)
    return GradeResult(marks=marks, score=calculate_total(marks), max_score=max_score)


def parse_mark(raw: object, max_points: float, min_points: float = 0.0) -> float:
    """Validate one instructor-entered mark: numeric and within [min_points, max_points]."""
    text = "" if raw is None else str(raw).strip()
    try:
        value = float(text)
    except ValueError:
        raise InvalidMarkError("Marks must be numbers.") from None
    if not math.isfinite(value):
        raise InvalidMarkError("Marks must be numbers.")
    if value < min_points or value > max_points:
        raise InvalidMarkError(f"Marks must be between {min_points:g} and {max_points:g}.")
    return round(value, 2)


def validate_marks(
    raw_marks: Mapping[str, object],
    points_by_question: Mapping[str, float],
    current_marks: Mapping[str, float],
    policy: str | None = "standard",
) -> dict[str, float]:
    """Return the full new marks dict, or raise InvalidMarkError.

    A question missing from ``raw_marks`` keeps its current mark. Entries for
    questions that are not part of the attempt are ignored.
    """
    is_negative = policy == "negative"
    new_marks: dict[str, float] = {}
    for position, (question_id, points) in enumerate(points_by_question.items(), start=1):
        min_points = round(-0.25 * points, 2) if is_negative else 0.0
        if question_id in raw_marks:
            try:
                new_marks[question_id] = parse_mark(raw_marks[question_id], points, min_points)
            except InvalidMarkError as exc:
                raise InvalidMarkError(f"Question {position}: {exc}") from None
        else:
            new_marks[question_id] = float(current_marks.get(question_id, 0.0))
    return new_marks
