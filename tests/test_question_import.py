"""FR22: CSV adapter and import service, called directly."""
import pytest

from quizapp.models.adapters.csv_question_adapter import CsvQuestionImportAdapter
from quizapp.models.repositories.question_repository import QuestionRepository
from quizapp.models.services.question_import_service import QuestionImportService

HEADER = "prompt,type,options,answer,points\n"

MIXED = HEADER + "\n".join([
    "What is Flask?,mcq,A framework|A database,A framework,2",    # row 2: ok
    ",mcq,a|b,a,1",                                                # row 3: no prompt
    "Write an essay,essay,,x,1",                                   # row 4: unknown type
    "Bad answer,mcq,a|b,c,1",                                      # row 5: answer not in options
    "Bad points,mcq,a|b,a,abc",                                    # row 6: bad points
    "Flask is Python,true_false,,true,1",                          # row 7: ok
    "What is Flask?,mcq,A framework|A database,A framework,2",    # row 8: duplicate
])


# ---- adapter -----------------------------------------------------------------
def test_adapter_turns_rows_into_service_format():
    rows = CsvQuestionImportAdapter().parse(HEADER + "What is Flask?,mcq,A framework|A database,A framework,2")
    assert rows == [{
        "row": 2, "prompt": "What is Flask?", "q_type": "mcq",
        "options": ["A framework", "A database"], "correct_answer": "A framework", "points": "2",
    }]


def test_adapter_refuses_empty_file_and_missing_columns():
    adapter = CsvQuestionImportAdapter()
    with pytest.raises(ValueError):
        adapter.parse("")
    with pytest.raises(ValueError):
        adapter.parse("prompt,type\nWhat?,mcq")


# ---- service -----------------------------------------------------------------
def test_valid_rows_are_saved_and_invalid_rows_are_listed(app):
    with app.app_context():
        result = QuestionImportService().import_text(MIXED)
        assert result["imported"] == 2
        assert [s["row"] for s in result["skipped"]] == [3, 4, 5, 6, 8]
        reasons = {s["row"]: s["reason"] for s in result["skipped"]}
        assert "cannot be empty" in reasons[3]
        assert "type" in reasons[4]
        assert "one of the options" in reasons[5]
        assert "whole number" in reasons[6]
        assert "already exists" in reasons[8]
        assert len(QuestionRepository().list_questions()) == 2


def test_file_without_questions_saves_nothing(app):
    with app.app_context():
        with pytest.raises(ValueError):
            QuestionImportService().import_text(HEADER)
        assert QuestionRepository().list_questions() == []