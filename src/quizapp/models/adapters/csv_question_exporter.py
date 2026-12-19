"""FR24: turns questions into the same CSV format that the FR22 import reads.

Text is written exactly as it is stored, so an exported file can be imported
again. The | sign separates options, so an option that contains | cannot be
imported back: the import reports that row as skipped.
"""
import csv
import io

from quizapp.models.adapters.csv_question_adapter import REQUIRED_COLUMNS


class CsvQuestionExporter:
    def write(self, questions: list[dict]) -> str:
        """Return CSV text: one header row plus one row per question."""
        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow(REQUIRED_COLUMNS)
        for q in questions:
            options = "" if q["q_type"] == "true_false" else "|".join(q["options"])
            writer.writerow([q["prompt"], q["q_type"], options, q["correct_answer"], q["points"]])
        return buffer.getvalue()
