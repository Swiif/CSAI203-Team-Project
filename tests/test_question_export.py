"""FR24: export the question bank to CSV through the real bank page."""
import csv
import io

from quizapp.models import question_model as qm


def add_questions(app):
    with app.app_context():
        qm.create_question("What is Flask?", "mcq", ["A framework", "A database"], "A framework", 2, [])
        qm.create_question("SQLite is a file, \"not\" a server", "true_false", [], "True", 1, [])
        qm.create_question("ما هي بايثون؟", "mcq", ["لغة", "-5"], "لغة", 3, [])


def rows_of(response):
    return list(csv.reader(io.StringIO(response.data.decode("utf-8-sig"))))


def test_export_has_the_import_columns_and_every_question(app, client, login):
    add_questions(app)
    login("instructor")
    response = client.get("/questions/export.csv")
    rows = rows_of(response)
    assert response.mimetype == "text/csv"
    assert "question-bank.csv" in response.headers["Content-Disposition"]
    assert rows[0] == ["prompt", "type", "options", "answer", "points"]
    assert len(rows) == 4
    assert ["What is Flask?", "mcq", "A framework|A database", "A framework", "2"] in rows


def test_exported_file_can_be_imported_again(app, client, login):
    add_questions(app)
    login("instructor")
    exported = client.get("/questions/export.csv").data
    with app.app_context():
        before = sorted((q["prompt"], q["q_type"], q["correct_answer"], q["points"]) for q in qm.list_questions())
        for q in qm.list_questions():
            qm.delete_question(q["id"])
        assert qm.list_questions() == []
    page = client.post("/questions/import", data={"file": (io.BytesIO(exported), "question-bank.csv")},
                       content_type="multipart/form-data", follow_redirects=True)
    assert b"Imported 3 question(s)" in page.data
    with app.app_context():
        after = sorted((q["prompt"], q["q_type"], q["correct_answer"], q["points"]) for q in qm.list_questions())
    assert after == before


def test_export_follows_the_filter_of_the_page(app, client, login):
    add_questions(app)
    login("instructor")
    rows = rows_of(client.get("/questions/export.csv?type=true_false"))
    assert [r[1] for r in rows[1:]] == ["true_false"]


def test_empty_bank_shows_a_message_and_no_file(client, login):
    login("instructor")
    response = client.get("/questions/export.csv", follow_redirects=True)
    assert response.mimetype == "text/html"
    assert b"There are no questions to export." in response.data


def test_students_get_403_and_visitors_go_to_login(client, login):
    assert "/login" in client.get("/questions/export.csv").headers["Location"]
    login("student")
    assert client.get("/questions/export.csv").status_code == 403


def test_bank_page_links_to_the_export(client, login):
    login("instructor")
    assert b"/questions/export.csv" in client.get("/questions").data
