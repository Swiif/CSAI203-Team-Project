"""FR22: import questions from a file, row by row.

The service only knows the row format produced by an adapter, never the file
format itself. Valid rows are saved; invalid rows are skipped and reported.
"""
from quizapp.models import question_model as qm
from quizapp.models.adapters.csv_question_adapter import CsvQuestionImportAdapter
from quizapp.models.repositories.question_repository import QuestionRepository


class QuestionImportService:
    def __init__(self, adapter=None, repo=None):
        self.adapter = adapter or CsvQuestionImportAdapter()
        self.repo = repo or QuestionRepository()

    def import_text(self, text: str) -> dict:
        """Return {"imported": int, "skipped": [{"row": int, "reason": str}]}.

        Raises ValueError (and saves nothing) if the file cannot be used at all.
        """
        rows = self.adapter.parse(text)
        if not rows:
            raise ValueError("The file has no questions.")

        imported = 0
        skipped = []
        seen = set()
        for item in rows:
            reason = self._check(item, seen)
            if reason:
                skipped.append({"row": item["row"], "reason": reason})
                continue
            self.repo.create(
                item["prompt"], item["q_type"], item["options"],
                item["correct_answer"], int(item["points"]), [],
            )
            seen.add(item["prompt"].lower())
            imported += 1
        return {"imported": imported, "skipped": skipped}

    def _check(self, item: dict, seen: set) -> str | None:
        """Return the reason a row must be skipped, or None if it is fine."""
        if item["q_type"] == "true_false":
            item["correct_answer"] = item["correct_answer"].capitalize()
            item["options"] = []
        error = qm.validate_question(
            item["prompt"], item["q_type"], item["options"],
            item["correct_answer"], item["points"],
        )
        if error:
            return error
        if item["prompt"].lower() in seen or self.repo.prompt_exists(item["prompt"]):
            return "This question already exists."
        return None