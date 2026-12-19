from quizapp.models.database import get_db


def add_attempt(app, student_id, title="Quiz 1", score=8, max_score=10, submitted=1, late=0):
    """Insert a quiz and one attempt directly, because Nouran's pages are not merged yet."""
    with app.app_context():
        db = get_db()
        quiz_id = db.execute("INSERT INTO quizzes (title) VALUES (?)", (title,)).lastrowid
        attempt_id = db.execute(
            "INSERT INTO attempts (quiz_id, student_id, started_at, submitted_at, is_submitted, is_late, score, max_score) "
            "VALUES (?, ?, '2026-12-18T10:00:00', '2026-12-18T10:30:00', ?, ?, ?, ?)",
            (quiz_id, student_id, submitted, late, score, max_score),
        ).lastrowid
        db.commit()
        return attempt_id


# ---- FR17: gradebook ----------------------------------------------------------
def test_empty_gradebook_shows_a_message(client, login):
    login("student")
    resp = client.get("/gradebook")
    assert resp.status_code == 200
    assert b"You have not taken any quizzes yet." in resp.data


def test_gradebook_lists_submitted_quiz_with_score_and_percentage(app, client, login, find_user):
    add_attempt(app, find_user("student").id, title="Flask basics", score=8, max_score=10)
    login("student")
    page = client.get("/gradebook")
    assert b"Flask basics" in page.data
    assert b"8 / 10" in page.data
    assert b"80%" in page.data


def test_unsubmitted_attempt_is_not_in_the_gradebook(app, client, login, find_user):
    add_attempt(app, find_user("student").id, title="Still in progress", submitted=0)
    login("student")
    page = client.get("/gradebook")
    assert b"Still in progress" not in page.data
    assert b"You have not taken any quizzes yet." in page.data


def test_gradebook_shows_only_my_own_attempts(app, client, login, make_user):
    other = make_user("other_student", role="student")
    add_attempt(app, other.id, title="Someone else's quiz")
    login("student")
    assert b"Someone else's quiz" not in client.get("/gradebook").data


def test_instructor_gets_403_on_the_gradebook(client, login):
    login("instructor")
    assert client.get("/gradebook").status_code == 403


# ---- FR16: result page --------------------------------------------------------
def test_student_sees_own_result(app, client, login, find_user):
    attempt_id = add_attempt(app, find_user("student").id, title="Flask basics")
    login("student")
    resp = client.get(f"/results/{attempt_id}")
    assert resp.status_code == 200
    assert b"Flask basics" in resp.data
    assert b"8 / 10" in resp.data
    assert b"80%" in resp.data
    assert b"30 min 0 s" in resp.data


def test_late_flag_is_shown_on_result(app, client, login, find_user):
    attempt_id = add_attempt(app, find_user("student").id, late=1)
    login("student")
    assert b"Late" in client.get(f"/results/{attempt_id}").data


def test_someone_elses_result_is_refused(app, client, login, make_user):
    other = make_user("other_student", role="student")
    attempt_id = add_attempt(app, other.id)
    login("student")
    assert client.get(f"/results/{attempt_id}").status_code == 404


def test_unknown_result_is_404(client, login):
    login("student")
    assert client.get("/results/999").status_code == 404


def test_instructor_gets_403_on_result_page(app, client, login, find_user):
    attempt_id = add_attempt(app, find_user("student").id)
    login("instructor")
    assert client.get(f"/results/{attempt_id}").status_code == 403