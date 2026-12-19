import pytest

from quizapp.models import grading


QUESTIONS = [
    {"id": 1, "correct_answer": "A", "points": 4},
    {"id": 2, "correct_answer": "True", "points": 4},
    {"id": 3, "correct_answer": "B", "points": 4},
]


def test_standard_grading_default_and_explicit():
    answers = {1: "a", 2: "False"}  # 1 صح، 2 غلط، 3 فاضي

    res_default = grading.grade_submission(QUESTIONS, answers)
    res_std = grading.grade_submission(QUESTIONS, answers, policy="standard")

    assert res_default == res_std
    assert res_std.marks == {"1": 4.0, "2": 0.0, "3": 0.0}
    assert res_std.score == 4.0
    assert res_std.max_score == 12.0


def test_negative_marking_scores_correctly():
    answers = {1: "A", 2: "False"}  # صح (+4)، غلط (-1)، فاضي (0)

    res = grading.grade_submission(QUESTIONS, answers, policy="negative")

    assert res.marks == {"1": 4.0, "2": -1.0, "3": 0.0}
    assert res.score == 3.0
    assert res.max_score == 12.0


def test_negative_marking_total_never_below_zero():
    answers = {1: "C", 2: "False", 3: "D"}  # كله غلط: -1 + -1 + -1 = -3 -> 0

    res = grading.grade_submission(QUESTIONS, answers, policy="negative")

    assert res.marks == {"1": -1.0, "2": -1.0, "3": -1.0}
    assert res.score == 0.0
    assert grading.calculate_total({"1": -2.0, "2": -1.0}) == 0.0


def test_validate_marks_respects_policy_minimum():
    points = {"1": 4.0}
    current = {"1": 0.0}

    # في الـ standard ممنوع السالب
    with pytest.raises(grading.InvalidMarkError):
        grading.validate_marks({"1": "-1"}, points, current, policy="standard")

    # في الـ negative مسموح لحد -0.25 * 4 = -1.0
    assert grading.validate_marks({"1": "-1"}, points, current, policy="negative") == {"1": -1.0}

    # أقل من -1.0 مرفوض
    with pytest.raises(grading.InvalidMarkError):
        grading.validate_marks({"1": "-1.5"}, points, current, policy="negative")
