"""FR13 grading engine and FR14 mark validation: pure unit tests (no app, no DB)."""
import pytest

from quizapp.models import grading

QUESTIONS = [
    {"id": 1, "correct_answer": "Paris", "points": 2},
    {"id": 2, "correct_answer": "True", "points": 3},
    {"id": 3, "correct_answer": "4", "points": 5},
]


def test_all_answers_correct():
    result = grading.grade_submission(QUESTIONS, {1: "Paris", 2: "True", 3: "4"})
    assert result.marks == {"1": 2, "2": 3, "3": 5}
    assert result.score == 10
    assert result.max_score == 10


def test_all_answers_wrong_score_zero():
    result = grading.grade_submission(QUESTIONS, {1: "Rome", 2: "False", 3: "5"})
    assert result.score == 0
    assert result.max_score == 10
    assert set(result.marks.values()) == {0}


def test_unanswered_questions_get_zero_and_still_listed():
    result = grading.grade_submission(QUESTIONS, {})
    assert result.marks == {"1": 0, "2": 0, "3": 0}
    assert result.score == 0


def test_blank_and_none_answers_are_zero():
    result = grading.grade_submission(QUESTIONS, {1: "", 2: "   ", 3: None})
    assert result.score == 0


def test_mixed_answers_add_only_correct_points():
    result = grading.grade_submission(QUESTIONS, {1: "Paris", 2: "False"})
    assert result.score == 2
    assert result.marks["1"] == 2 and result.marks["2"] == 0


def test_case_and_whitespace_are_ignored_and_unknown_ids_dropped():
    result = grading.grade_submission(QUESTIONS, {"2": "  tRuE ", 99: "x"})
    assert result.score == 3
    assert "99" not in result.marks


def test_calculate_total_sums_marks():
    assert grading.calculate_total({"1": 1.5, "2": 2}) == 3.5


def test_parse_mark_accepts_range_and_rounds():
    assert grading.parse_mark("2.5", 5) == 2.5
    assert grading.parse_mark(" 0 ", 5) == 0
    assert grading.parse_mark("5", 5) == 5


@pytest.mark.parametrize("bad", ["abc", "", "-1", "5.01", "nan", "inf", None])
def test_parse_mark_rejects_bad_values(bad):
    with pytest.raises(grading.InvalidMarkError):
        grading.parse_mark(bad, 5)


def test_validate_marks_keeps_missing_and_names_the_question():
    points = {"1": 2.0, "2": 3.0}
    assert grading.validate_marks({"1": "1"}, points, {"1": 2, "2": 3}) == {"1": 1, "2": 3}
    with pytest.raises(grading.InvalidMarkError, match="Question 2"):
        grading.validate_marks({"2": "9"}, points, {})
