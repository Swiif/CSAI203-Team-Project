from quizapp.models.question_model import validate_question


def valid_mcq(points):
    """Call validate_question with a good multiple-choice question and the given points."""
    return validate_question(
        "What does MVC stand for?",
        "mcq",
        ["Model View Controller", "Main Visual Code"],
        "Model View Controller",
        points,
    )


def test_huge_points_value_is_refused():
    # Old bug: a 20-digit number crashed the CSV upload
    assert valid_mcq("12345678901234567890") == "Points cannot be more than 1000."


def test_points_above_1000_are_refused_but_1000_is_allowed():
    assert valid_mcq("1001") == "Points cannot be more than 1000."
    assert valid_mcq("1000") is None