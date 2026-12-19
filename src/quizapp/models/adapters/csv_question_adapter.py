"""Adapter: turns CSV text into the row format the import service expects.

The service never sees CSV. Another file format would only need another adapter
with the same parse() method.
"""
import csv
import io

REQUIRED_COLUMNS = ("prompt", "type", "options", "answer", "points")


class CsvQuestionImportAdapter:
    def parse(self, text: str) -> list[dict]:
        """Return one dict per data row; raise ValueError for an unusable file."""
        try:
            # newline=None turns old Mac (\r) and Windows (\r\n) line endings into \n
            reader = csv.DictReader(io.StringIO(text, newline=None))
            if not reader.fieldnames:
                raise ValueError("The file is empty.")
            headers = [h.strip().lower() for h in reader.fieldnames if h]
            missing = [c for c in REQUIRED_COLUMNS if c not in headers]
            if missing:
                raise ValueError("Missing columns: " + ", ".join(missing) + ".")

            rows = []
            for number, raw in enumerate(reader, start=2):  # row 1 is the header
                row = {k.strip().lower(): (v or "").strip() for k, v in raw.items() if k}
                if not any(row.values()):
                    continue  # skip blank lines
                rows.append(
                    {
                        "row": number,
                        "prompt": row["prompt"],
                        "q_type": row["type"].lower(),
                        "options": [o.strip() for o in row["options"].split("|") if o.strip()],
                        "correct_answer": row["answer"],
                        "points": row["points"],
                    }
                )
            return rows
        except csv.Error:
            raise ValueError("The file could not be read as CSV.")