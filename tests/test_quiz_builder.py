"""Quiz builder, scheduling, publishing, class summary and CSV export (FR6-FR8, FR10, FR18, FR19).

Every test goes through the real pages with app.test_client(), like tests/test_auth_web.py.
Data that other modules own (questions, attempts) is inserted directly with SQL.
"""
import csv
import io

import pytest

from quizapp.models.database import get_db

START = "2026-12-20T10:00"
END = "2026-12-20T12:00"


# ---------------------------------------------------------------- helpers
def run_sql(app, sql, params=()):
    with app.app_context():
        db = get_db()
        cursor = db.execute(sql, params)
        db.commit()
        return cursor.lastrowid


def query(app, sql, params=()):
    with app.app_context():
        return [dict(row) for row in get_db().execute(sql, params).fetchall()]


def quiz_row(app, quiz_id):
    return query(app, "SELECT * FROM quizzes WHERE id = ?", (quiz_id,))[0]


def signed_in(app, username):
    client = app.test_client()
    client.post("/login", data={"identifier": username, "password": "pass123"})
    return client


@pytest.fixture
def instructor(app):
    return signed_in(app, "instructor")


@pytest.fixture
def instructor_id(find_user):
    return find_user("instructor").id


@pytest.fixture
def make_quiz(app, instructor_id):
    def _make(title="Midterm", owner=None, published=0, start=None, end=None):
        return run_sql(
            app,
            """INSERT INTO quizzes (title, instructor_id, duration_minutes, is_published, start_time, end_time)
               VALUES (?, ?, 30, ?, ?, ?)""",
            (title, owner or instructor_id, published, start, end),
        )

    return _make


@pytest.fixture
def make_question(app):
    def _make(prompt="2 + 2 = 4?", points=1):
        return run_sql(
            app,
            """INSERT INTO questions (prompt, q_type, options_json, correct_answer, points, created_at)
               VALUES (?, 'true_false', NULL, 'True', ?, '2026-12-01T00:00:00')""",
            (prompt, points),
        )

    return _make


@pytest.fixture
def make_submission(app, make_user):
    def _make(quiz_id, username, full_name, score, max_score=10, late=0, submitted=1):
        student = make_user(username, role="student", full_name=full_name)
        return run_sql(
            app,
            """INSERT INTO attempts (quiz_id, student_id, started_at, submitted_at, is_submitted, is_late, score, max_score)
               VALUES (?, ?, '2026-12-20T10:00:00', '2026-12-20T10:20:00', ?, ?, ?, ?)""",
            (quiz_id, student.id, submitted, late, score, max_score),
        )

    return _make


def attach(client, quiz_id, points_by_question):
    data = {"question_ids": [str(q) for q in points_by_question]}
    data.update({f"points_{q}": str(p) for q, p in points_by_question.items()})
    return client.post(f"/quizzes/{quiz_id}/questions", data=data, follow_redirects=True)


def read_csv(response):
    return list(csv.reader(io.StringIO(response.get_data(as_text=True).lstrip("\ufeff"))))


# ---------------------------------------------------------------- FR6 create / edit / list
def test_create_quiz_is_a_draft_owned_by_the_signed_in_instructor(app, instructor, instructor_id):
    response = instructor.post(
        "/quizzes/new",
        data={"title": "Week 1", "description": "Intro", "duration_minutes": "45", "show_feedback": "1",
              "instructor_id": "999"},  # a forged owner must be ignored
    )
    assert response.status_code == 302
    quiz = query(app, "SELECT * FROM quizzes")[0]
    assert quiz["title"] == "Week 1"
    assert quiz["instructor_id"] == instructor_id
    assert quiz["is_published"] == 0
    assert quiz["duration_minutes"] == 45
    assert quiz["show_feedback"] == 1


def test_show_feedback_checkbox_off_is_saved_as_zero(app, instructor):
    instructor.post("/quizzes/new", data={"title": "Quiet", "duration_minutes": "10"})
    assert query(app, "SELECT show_feedback FROM quizzes")[0]["show_feedback"] == 0


@pytest.mark.parametrize("duration", ["0", "-5", "abc", "", "1.5", "99999999999999999999", "1441"])
def test_bad_duration_is_refused_without_a_500(app, instructor, duration):
    response = instructor.post("/quizzes/new", data={"title": "Bad", "duration_minutes": duration})
    assert response.status_code == 400
    assert query(app, "SELECT * FROM quizzes") == []


@pytest.mark.parametrize("title", ["", "   ", "x" * 201])
def test_bad_title_is_refused(app, instructor, title):
    response = instructor.post("/quizzes/new", data={"title": title, "duration_minutes": "10"})
    assert response.status_code == 400
    assert b"title" in response.data.lower()
    assert query(app, "SELECT * FROM quizzes") == []


def test_edit_details_are_saved(app, instructor, make_quiz):
    quiz_id = make_quiz()
    instructor.post(f"/quizzes/{quiz_id}/edit",
                    data={"title": "Renamed", "description": "New", "duration_minutes": "90", "show_feedback": "1"})
    quiz = quiz_row(app, quiz_id)
    assert (quiz["title"], quiz["description"], quiz["duration_minutes"]) == ("Renamed", "New", 90)


def test_list_shows_only_my_quizzes_and_filters_by_status(app, instructor, make_user, make_quiz):
    other = make_user("teacher2", role="instructor")
    make_quiz("My draft")
    make_quiz("My published", published=1)
    make_quiz("Someone else's", owner=other.id)

    page = instructor.get("/quizzes").get_data(as_text=True)
    assert "My draft" in page and "My published" in page and "Someone else" not in page

    drafts = instructor.get("/quizzes?status=draft").get_data(as_text=True)
    assert "My draft" in drafts and "My published" not in drafts
    published = instructor.get("/quizzes?status=published").get_data(as_text=True)
    assert "My published" in published and "My draft" not in published
    assert instructor.get("/quizzes?status=nonsense").status_code == 200


def test_admin_sees_every_quiz(app, make_quiz):
    make_quiz("Instructor quiz")
    admin = signed_in(app, "admin")
    assert "Instructor quiz" in admin.get("/quizzes").get_data(as_text=True)


def test_list_links_to_the_passcode_page(instructor, make_quiz):
    quiz_id = make_quiz()
    assert f"/quizzes/{quiz_id}/passcode" in instructor.get("/quizzes").get_data(as_text=True)


@pytest.mark.parametrize("method,path", [
    ("get", "/quizzes"), ("get", "/quizzes/new"), ("post", "/quizzes/new"),
    ("get", "/quizzes/{id}/edit"), ("post", "/quizzes/{id}/edit"), ("post", "/quizzes/{id}/questions"),
    ("post", "/quizzes/{id}/schedule"), ("post", "/quizzes/{id}/publish"), ("post", "/quizzes/{id}/delete"),
    ("get", "/quizzes/{id}/summary"), ("get", "/quizzes/{id}/export.csv"),
])
def test_students_get_403_on_every_instructor_page(app, make_quiz, method, path):
    quiz_id = make_quiz()
    student = signed_in(app, "student")
    assert getattr(student, method)(path.format(id=quiz_id)).status_code == 403


@pytest.mark.parametrize("method,path,data", [
    ("get", "/quizzes/{id}/edit", None),
    ("post", "/quizzes/{id}/edit", {"title": "Hacked", "duration_minutes": "5"}),
    ("post", "/quizzes/{id}/questions", {}),
    ("post", "/quizzes/{id}/schedule", {"start_time": START, "end_time": END}),
    ("post", "/quizzes/{id}/publish", {"publish": "1"}),
    ("post", "/quizzes/{id}/delete", {}),
    ("get", "/quizzes/{id}/summary", None),
    ("get", "/quizzes/{id}/export.csv", None),
])
def test_another_instructor_cannot_touch_my_quiz(app, make_user, make_quiz, method, path, data):
    quiz_id = make_quiz("Mine")
    make_user("teacher2", role="instructor")
    other = signed_in(app, "teacher2")
    response = getattr(other, method)(path.format(id=quiz_id), **({"data": data} if data is not None else {}))
    assert response.status_code == 403
    assert quiz_row(app, quiz_id)["title"] == "Mine"
    assert quiz_row(app, quiz_id)["is_published"] == 0


def test_unknown_quiz_gives_404(instructor):
    assert instructor.get("/quizzes/999/edit").status_code == 404
    assert instructor.post("/quizzes/999/delete").status_code == 404
    assert instructor.get("/quizzes/999/summary").status_code == 404


# ---------------------------------------------------------------- FR7 attach questions
def test_attaching_questions_saves_quiz_points_and_updates_the_total(app, instructor, make_quiz, make_question):
    quiz_id = make_quiz()
    q1, q2 = make_question("Q1", points=1), make_question("Q2", points=1)

    attach(instructor, quiz_id, {q1: 5, q2: 3})

    rows = query(app, "SELECT question_id, points FROM quiz_questions WHERE quiz_id = ? ORDER BY question_id", (quiz_id,))
    assert rows == [{"question_id": q1, "points": 5}, {"question_id": q2, "points": 3}]
    assert quiz_row(app, quiz_id)["total_points"] == 8  # the old bug left this at 0


def test_unticking_a_question_updates_the_total_again(app, instructor, make_quiz, make_question):
    quiz_id = make_quiz()
    q1, q2 = make_question("Q1"), make_question("Q2")
    attach(instructor, quiz_id, {q1: 4, q2: 6})
    attach(instructor, quiz_id, {q2: 6})
    assert quiz_row(app, quiz_id)["total_points"] == 6
    assert len(query(app, "SELECT * FROM quiz_questions WHERE quiz_id = ?", (quiz_id,))) == 1


@pytest.mark.parametrize("points", ["0", "-1", "abc", "", "1001", "99999999999999999999"])
def test_invalid_points_are_refused_and_nothing_changes(app, instructor, make_quiz, make_question, points):
    quiz_id = make_quiz()
    q1, q2 = make_question("Q1"), make_question("Q2")
    attach(instructor, quiz_id, {q1: 2})

    response = attach(instructor, quiz_id, {q1: 2, q2: points})

    assert b"Points" in response.data
    assert [r["question_id"] for r in query(app, "SELECT question_id FROM quiz_questions WHERE quiz_id = ?", (quiz_id,))] == [q1]
    assert quiz_row(app, quiz_id)["total_points"] == 2


def test_unknown_question_id_is_refused(app, instructor, make_quiz):
    quiz_id = make_quiz()
    response = attach(instructor, quiz_id, {999: 1})
    assert response.status_code == 200 and b"does not exist" in response.data
    assert query(app, "SELECT * FROM quiz_questions") == []
    assert instructor.post(f"/quizzes/{quiz_id}/questions", data={"question_ids": "x"}, follow_redirects=True).status_code == 200


def test_questions_of_a_published_quiz_cannot_change(app, instructor, make_quiz, make_question):
    quiz_id = make_quiz()
    q1 = make_question()
    attach(instructor, quiz_id, {q1: 1})
    run_sql(app, "UPDATE quizzes SET is_published = 1, start_time = ?, end_time = ? WHERE id = ?", (START, END, quiz_id))
    response = attach(instructor, quiz_id, {})
    assert b"Unpublish the quiz" in response.data
    assert len(query(app, "SELECT * FROM quiz_questions WHERE quiz_id = ?", (quiz_id,))) == 1


def test_questions_cannot_change_once_students_have_attempts(app, instructor, make_quiz, make_question, make_submission):
    quiz_id = make_quiz()
    q1 = make_question()
    attach(instructor, quiz_id, {q1: 1})
    make_submission(quiz_id, "s1", "Alice", 1, 1)
    response = attach(instructor, quiz_id, {})
    assert b"already has attempts" in response.data
    assert len(query(app, "SELECT * FROM quiz_questions WHERE quiz_id = ?", (quiz_id,))) == 1


# ---------------------------------------------------------------- FR8 schedule
def test_schedule_is_really_saved(app, instructor, make_quiz):
    """The old code wrote start_at/end_at, which are not columns, so nothing was stored."""
    quiz_id = make_quiz()
    response = instructor.post(f"/quizzes/{quiz_id}/schedule", data={"start_time": START, "end_time": END})
    assert response.status_code == 302
    quiz = quiz_row(app, quiz_id)
    assert (quiz["start_time"], quiz["end_time"]) == (START, END)


@pytest.mark.parametrize("start,end", [(END, START), (START, START)])
def test_end_not_after_start_is_refused_and_nothing_is_saved(app, instructor, make_quiz, start, end):
    quiz_id = make_quiz()
    response = instructor.post(f"/quizzes/{quiz_id}/schedule", data={"start_time": start, "end_time": end},
                               follow_redirects=True)
    assert b"end time must be after the start time" in response.data
    quiz = quiz_row(app, quiz_id)
    assert quiz["start_time"] is None and quiz["end_time"] is None


@pytest.mark.parametrize("bad", ["", "not-a-date", "2026-13-40T99:99"])
def test_invalid_dates_are_refused(app, instructor, make_quiz, bad):
    quiz_id = make_quiz()
    response = instructor.post(f"/quizzes/{quiz_id}/schedule", data={"start_time": bad, "end_time": bad},
                               follow_redirects=True)
    assert b"valid" in response.data
    assert quiz_row(app, quiz_id)["start_time"] is None


def test_a_refused_schedule_keeps_the_old_one(app, instructor, make_quiz):
    quiz_id = make_quiz(start=START, end=END)
    instructor.post(f"/quizzes/{quiz_id}/schedule", data={"start_time": END, "end_time": START})
    assert quiz_row(app, quiz_id)["start_time"] == START


# ---------------------------------------------------------------- FR10 publish / unpublish / delete
def publish(client, quiz_id, value="1"):
    return client.post(f"/quizzes/{quiz_id}/publish", data={"publish": value}, follow_redirects=True)


def test_publish_is_refused_without_questions(app, instructor, make_quiz):
    quiz_id = make_quiz(start=START, end=END)
    response = publish(instructor, quiz_id)
    assert b"at least one question" in response.data
    assert quiz_row(app, quiz_id)["is_published"] == 0


def test_publish_is_refused_without_a_schedule(app, instructor, make_quiz, make_question):
    quiz_id = make_quiz()
    attach(instructor, quiz_id, {make_question(): 1})
    response = publish(instructor, quiz_id)
    assert b"valid start and end time" in response.data
    assert quiz_row(app, quiz_id)["is_published"] == 0


def test_publish_then_unpublish(app, instructor, make_quiz, make_question):
    quiz_id = make_quiz(start=START, end=END)
    attach(instructor, quiz_id, {make_question(): 1})

    publish(instructor, quiz_id, "1")
    assert quiz_row(app, quiz_id)["is_published"] == 1
    publish(instructor, quiz_id, "0")  # the old code had no unpublish
    assert quiz_row(app, quiz_id)["is_published"] == 0


def test_delete_removes_a_draft_and_its_question_links(app, instructor, make_quiz, make_question):
    quiz_id = make_quiz()
    attach(instructor, quiz_id, {make_question(): 1})
    response = instructor.post(f"/quizzes/{quiz_id}/delete", follow_redirects=True)
    assert b"deleted" in response.data
    assert query(app, "SELECT * FROM quizzes") == []
    assert query(app, "SELECT * FROM quiz_questions") == []
    assert len(query(app, "SELECT * FROM questions")) == 1  # the bank itself is untouched


def test_delete_is_refused_when_students_have_attempts(app, instructor, make_quiz, make_submission):
    quiz_id = make_quiz()
    make_submission(quiz_id, "s1", "Alice", 5)
    response = instructor.post(f"/quizzes/{quiz_id}/delete", follow_redirects=True)
    assert b"cannot be deleted" in response.data
    assert len(query(app, "SELECT * FROM quizzes")) == 1
    assert len(query(app, "SELECT * FROM attempts")) == 1  # the old code silently deleted these


def test_deleting_a_quiz_removes_its_passcode(app, instructor, make_quiz):
    quiz_id = make_quiz()
    instructor.post(f"/quizzes/{quiz_id}/passcode", data={"passcode": "quiz123"})
    assert len(query(app, "SELECT * FROM quiz_passcodes")) == 1
    instructor.post(f"/quizzes/{quiz_id}/delete")
    assert query(app, "SELECT * FROM quiz_passcodes") == []


def test_edit_page_renders_all_sections(instructor, make_quiz, make_question):
    quiz_id = make_quiz()
    make_question("Is the sky blue?")
    page = instructor.get(f"/quizzes/{quiz_id}/edit").get_data(as_text=True)
    for text in ("Details", "Questions", "Schedule", "Publish", "Is the sky blue?", "Passcode"):
        assert text in page


def test_edit_page_of_a_quiz_with_attempts_disables_delete(instructor, make_quiz, make_submission):
    quiz_id = make_quiz()
    make_submission(quiz_id, "s1", "Alice", 5)
    page = instructor.get(f"/quizzes/{quiz_id}/edit").get_data(as_text=True)
    assert "cannot be deleted" in page and "disabled" in page


# ---------------------------------------------------------------- FR18 class summary
def test_summary_numbers(instructor, make_quiz, make_submission):
    quiz_id = make_quiz()
    make_submission(quiz_id, "s1", "Alice Adams", 8)
    make_submission(quiz_id, "s2", "Bob Brown", 4, late=1)
    make_submission(quiz_id, "s3", "Cara Cole", 6)
    make_submission(quiz_id, "s4", "Dan Draft", 0, submitted=0)  # never submitted: not counted

    page = instructor.get(f"/quizzes/{quiz_id}/summary").get_data(as_text=True)

    assert "<h2>3</h2>" in page          # submissions
    assert "<h2>6.0</h2>" in page        # average of 8, 4, 6
    assert "<h2>8</h2>" in page and "<h2>4</h2>" in page  # highest and lowest
    assert "Alice Adams" in page and "Dan Draft" not in page
    assert "80.0%" in page               # 8 / 10
    assert "Late" in page


def test_summary_search_by_student_name(instructor, make_quiz, make_submission):
    quiz_id = make_quiz()
    make_submission(quiz_id, "s1", "Alice Adams", 8)
    make_submission(quiz_id, "s2", "Bob Brown", 4)
    page = instructor.get(f"/quizzes/{quiz_id}/summary?q=bob").get_data(as_text=True)
    assert "Bob Brown" in page and "Alice Adams" not in page
    assert "<h2>2</h2>" in page  # the numbers still describe the whole class
    assert "No student matches" in instructor.get(f"/quizzes/{quiz_id}/summary?q=zzz").get_data(as_text=True)


def test_summary_search_treats_sql_wildcards_as_plain_text(instructor, make_quiz, make_submission):
    quiz_id = make_quiz()
    make_submission(quiz_id, "s1", "Alice Adams", 8)
    assert "Alice Adams" not in instructor.get(f"/quizzes/{quiz_id}/summary?q=%25").get_data(as_text=True)


def test_summary_empty_state_disables_the_export_button(instructor, make_quiz):
    quiz_id = make_quiz()
    page = instructor.get(f"/quizzes/{quiz_id}/summary").get_data(as_text=True)
    assert "No one has submitted this quiz yet" in page
    assert "disabled" in page and "No submissions to export yet" in page
    assert "export.csv" not in page


def test_summary_rows_link_to_the_grading_page_when_it_exists(app, make_quiz, make_submission):
    def grade_attempt(attempt_id):
        return "grading page"

    app.add_url_rule("/attempts/<int:attempt_id>/grade", endpoint="submissions.grade_attempt", view_func=grade_attempt)
    quiz_id = make_quiz()
    attempt_id = make_submission(quiz_id, "s1", "Alice", 5)
    page = signed_in(app, "instructor").get(f"/quizzes/{quiz_id}/summary").get_data(as_text=True)
    assert f"/attempts/{attempt_id}/grade" in page


def test_summary_has_no_grading_link_before_that_page_exists(instructor, make_quiz, make_submission):
    quiz_id = make_quiz()
    make_submission(quiz_id, "s1", "Alice", 5)
    assert "/grade" not in instructor.get(f"/quizzes/{quiz_id}/summary").get_data(as_text=True)


# ---------------------------------------------------------------- FR19 CSV export
def test_csv_content_and_headers(instructor, make_quiz, make_submission):
    quiz_id = make_quiz()
    make_submission(quiz_id, "s1", "Alice Adams", 8)
    make_submission(quiz_id, "s2", "Bob Brown", 4, late=1)

    response = instructor.get(f"/quizzes/{quiz_id}/export.csv")

    assert response.status_code == 200
    assert response.mimetype == "text/csv"
    assert f'filename="quiz-{quiz_id}-results.csv"' in response.headers["Content-Disposition"]
    assert response.headers["Content-Disposition"].startswith("attachment")
    rows = read_csv(response)
    assert rows[0] == ["Student", "Username", "Score", "Max score", "Percentage", "Submitted at", "Late"]
    assert rows[1] == ["Alice Adams", "s1", "8", "10", "80.0", "2026-12-20T10:20:00", "No"]
    assert rows[2][0] == "Bob Brown" and rows[2][-1] == "Yes"
    assert len(rows) == 3


def test_csv_without_submissions_redirects_back_to_the_summary(instructor, make_quiz):
    quiz_id = make_quiz()
    response = instructor.get(f"/quizzes/{quiz_id}/export.csv")
    assert response.status_code == 302 and f"/quizzes/{quiz_id}/summary" in response.headers["Location"]


def test_csv_does_not_let_a_student_name_run_as_a_formula(instructor, make_quiz, make_submission):
    quiz_id = make_quiz()
    make_submission(quiz_id, "s1", '=HYPERLINK("http://evil.example")', 5)
    rows = read_csv(instructor.get(f"/quizzes/{quiz_id}/export.csv"))
    assert rows[1][0].startswith("'=")


def test_csv_keeps_arabic_names_readable(instructor, make_quiz, make_submission):
    quiz_id = make_quiz()
    make_submission(quiz_id, "s1", "أحمد نافع", 5)
    response = instructor.get(f"/quizzes/{quiz_id}/export.csv")
    assert response.data.startswith(b"\xef\xbb\xbf")  # UTF-8 BOM, so Excel opens it correctly
    assert read_csv(response)[1][0] == "أحمد نافع"
