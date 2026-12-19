"""FR22: CSV import through the real bank page."""
import io

CSV = (
    b"prompt,type,options,answer,points\n"
    b"What is Flask?,mcq,A framework|A database,A framework,2\n"
    b",mcq,a|b,a,1\n"
)


def upload(client, content, name="questions.csv"):
    return client.post(
        "/questions/import",
        data={"file": (io.BytesIO(content), name)},
        content_type="multipart/form-data",
        follow_redirects=True,
    )


def test_instructor_imports_valid_rows_and_sees_skipped_ones(client, login):
    login("instructor")
    resp = upload(client, CSV)
    assert b"Imported 1 question(s)" in resp.data
    assert b"Row 3 skipped" in resp.data
    assert b"What is Flask?" in resp.data


def test_student_gets_403_on_import(client, login):
    login("student")
    assert upload(client, CSV).status_code == 403


def test_non_csv_file_is_refused(client, login):
    login("instructor")
    assert b"must be a .csv file" in upload(client, b"hello", "notes.txt").data


def test_no_file_is_refused(client, login):
    login("instructor")
    resp = client.post("/questions/import", follow_redirects=True)
    assert b"Choose a CSV file first" in resp.data


def test_file_without_questions_saves_nothing(client, login):
    login("instructor")
    resp = upload(client, b"prompt,type,options,answer,points\n")
    assert b"has no questions" in resp.data
    assert b"No questions found" in client.get("/questions").data


def test_missing_columns_are_refused(client, login):
    login("instructor")
    assert b"Missing columns" in upload(client, b"prompt,type\nWhat?,mcq\n").data


def test_unreadable_file_is_refused(client, login):
    login("instructor")
    assert b"UTF-8" in upload(client, b"\xff\xfe\xfa").data