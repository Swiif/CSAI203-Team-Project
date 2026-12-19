import pytest

from quizapp.models.adapters.csv_question_adapter import CsvQuestionImportAdapter


def test_old_mac_line_endings_are_read():
    text = "prompt,type,options,answer,points\rWhat is 2+2?,mcq,3|4,4,1\r"
    rows = CsvQuestionImportAdapter().parse(text)
    assert len(rows) == 1
    assert rows[0]["prompt"] == "What is 2+2?"
    assert rows[0]["row"] == 2


def test_very_long_cell_gives_a_clean_error():
    text = "prompt,type,options,answer,points\n" + "x" * 200000 + ",mcq,a|b,a,1\n"
    with pytest.raises(ValueError, match="could not be read as CSV"):
        CsvQuestionImportAdapter().parse(text)