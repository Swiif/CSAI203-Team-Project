"""FR9 Access control (passcode), end to end and at service level.

SRS FR9: instructors protect a quiz with a passcode; students are asked for it
before the quiz starts; an incorrect code denies access. UC9: a blank field
removes the passcode.
"""
import pytest
from flask import g

from quizapp.controllers.access.gate import passcode_required
from quizapp.controllers.decorators import login_required
from quizapp.models.database import get_db
from quizapp.models.services.errors import ForbiddenError, NotFoundError, ValidationError
from quizapp.models.services.quiz_access_service import QuizAccessService


@pytest.fixture
def make_quiz(app):
    def _make(title="Midterm", published=True):
        with app.app_context():
            db = get_db()
            cursor = db.execute("INSERT INTO quizzes (title, is_published) VALUES (?, ?)", (title, int(published)))
            db.commit()
            return cursor.lastrowid

    return _make


@pytest.fixture
def start_route(app):
    """Stands in for Nouran's start-quiz page until it exists."""

    @login_required
    @passcode_required
    def take_quiz(quiz_id):
        return f"started quiz {quiz_id}"

    # same URL and endpoint name the passcode page sends students to afterwards
    if "submissions.take_quiz" in app.view_functions:  # the real page exists: stand in for it
        app.view_functions["submissions.take_quiz"] = take_quiz
    else:
        app.add_url_rule("/quizzes/<int:quiz_id>/take", endpoint="submissions.take_quiz", view_func=take_quiz)

    @app.post("/api/test-start/<int:quiz_id>")
    @login_required
    @passcode_required
    def api_start(quiz_id):
        return {"started": quiz_id}

    return "/quizzes/{}/take"


def ensure_owner_column(db):
    """Add quizzes.instructor_id only if the schema does not have it yet."""
    columns = {row["name"] for row in db.execute("PRAGMA table_info(quizzes)")}
    if "instructor_id" not in columns:
        db.execute("ALTER TABLE quizzes ADD COLUMN instructor_id INTEGER")


def set_passcode(client, quiz_id, passcode):
    return client.post(f"/quizzes/{quiz_id}/passcode", data={"passcode": passcode}, follow_redirects=True)


def as_student(app):
    client = app.test_client()
    client.post("/login", data={"identifier": "student", "password": "pass123"})
    return client


# ---------------------------------------------------------------- instructor side
def test_instructor_sets_a_passcode(login, client, make_quiz):
    quiz_id = make_quiz()
    login("instructor")
    page = client.get(f"/quizzes/{quiz_id}/passcode").get_data(as_text=True)
    assert "Open, no passcode" in page

    page = set_passcode(client, quiz_id, "  quiz123  ").get_data(as_text=True)
    assert "Passcode saved." in page
    assert "Passcode required" in page


def test_blank_passcode_removes_it(login, client, make_quiz):
    """UC9 extension 1a."""
    quiz_id = make_quiz()
    login("instructor")
    set_passcode(client, quiz_id, "quiz123")
    page = set_passcode(client, quiz_id, "").get_data(as_text=True)
    assert "Passcode removed." in page
    assert "Open, no passcode" in page


@pytest.mark.parametrize("passcode", ["abc", "x" * 33])
def test_passcode_length_is_checked(login, client, make_quiz, passcode):
    quiz_id = make_quiz()
    login("instructor")
    page = set_passcode(client, quiz_id, passcode).get_data(as_text=True)
    assert "must be 4-32 characters" in page
    assert "Open, no passcode" in page


def test_passcode_is_stored_hashed(app, login, client, make_quiz):
    quiz_id = make_quiz()
    login("instructor")
    set_passcode(client, quiz_id, "quiz123")
    with app.app_context():
        stored = get_db().execute("SELECT passcode_hash FROM quiz_passcodes WHERE quiz_id = ?", (quiz_id,)).fetchone()[0]
    assert stored != "quiz123"
    assert "quiz123" not in stored


def test_students_cannot_open_the_settings_page(login, client, make_quiz):
    quiz_id = make_quiz()
    login("student")
    assert client.get(f"/quizzes/{quiz_id}/passcode").status_code == 403
    assert client.post(f"/quizzes/{quiz_id}/passcode", data={"passcode": "hack1234"}).status_code == 403


def test_unknown_quiz_gives_404(login, client):
    login("instructor")
    assert client.get("/quizzes/999/passcode").status_code == 404


def test_only_the_quiz_owner_can_change_it_once_quizzes_have_owners(app, make_user, make_quiz):
    """When the quizzes table gets instructor_id, other instructors are refused."""
    quiz_id = make_quiz()
    other = make_user("other_teacher", role="instructor")
    with app.app_context():
        db = get_db()
        ensure_owner_column(db)
        owner_id = db.execute("SELECT id FROM users WHERE username = 'instructor'").fetchone()[0]
        db.execute("UPDATE quizzes SET instructor_id = ? WHERE id = ?", (owner_id, quiz_id))
        db.commit()
        service = QuizAccessService()
        with pytest.raises(ForbiddenError):
            service.set_passcode({"id": other.id, "role": "instructor"}, quiz_id, "quiz123")
        assert service.set_passcode({"id": owner_id, "role": "instructor"}, quiz_id, "quiz123") == "set"
        assert service.set_passcode({"id": 999, "role": "admin"}, quiz_id, "") == "removed"


# ---------------------------------------------------------------- student side
def test_student_is_asked_for_the_passcode_before_starting(app, login, client, make_quiz, start_route):
    quiz_id = make_quiz()
    login("instructor")
    set_passcode(client, quiz_id, "quiz123")

    student = as_student(app)
    response = student.get(start_route.format(quiz_id))
    assert response.status_code == 302
    assert f"/quizzes/{quiz_id}/enter?next=" in response.headers["Location"]

    page = student.get(response.headers["Location"]).get_data(as_text=True)
    assert "Enter quiz passcode" in page and "Midterm" in page


def test_wrong_passcode_denies_access(app, login, client, make_quiz, start_route):
    """FR9 alternative: an incorrect code denies access."""
    quiz_id = make_quiz()
    login("instructor")
    set_passcode(client, quiz_id, "quiz123")

    student = as_student(app)
    page = student.post(f"/quizzes/{quiz_id}/enter", data={"passcode": "wrong"}).get_data(as_text=True)
    assert "Incorrect passcode." in page
    assert student.get(start_route.format(quiz_id)).status_code == 302


def test_right_passcode_opens_the_quiz(app, login, client, make_quiz, start_route):
    quiz_id = make_quiz()
    login("instructor")
    set_passcode(client, quiz_id, "quiz123")

    student = as_student(app)
    target = start_route.format(quiz_id)
    response = student.post(f"/quizzes/{quiz_id}/enter?next={target}", data={"passcode": "quiz123"})
    assert response.headers["Location"] == target
    assert student.get(target).get_data(as_text=True) == f"started quiz {quiz_id}"


def test_after_the_passcode_the_student_goes_to_the_start_page_by_default(app, login, client, make_quiz, start_route):
    quiz_id = make_quiz()
    login("instructor")
    set_passcode(client, quiz_id, "quiz123")
    student = as_student(app)
    response = student.post(f"/quizzes/{quiz_id}/enter", data={"passcode": "quiz123"})
    assert response.headers["Location"] == start_route.format(quiz_id)


def test_open_quiz_needs_no_passcode(app, make_quiz, start_route):
    quiz_id = make_quiz()
    student = as_student(app)
    assert student.get(start_route.format(quiz_id)).status_code == 200
    assert student.get(f"/quizzes/{quiz_id}/enter").status_code == 302


def test_changing_the_passcode_asks_students_again(app, login, client, make_quiz, start_route):
    quiz_id = make_quiz()
    login("instructor")
    set_passcode(client, quiz_id, "first-code")
    student = as_student(app)
    student.post(f"/quizzes/{quiz_id}/enter", data={"passcode": "first-code"})
    assert student.get(start_route.format(quiz_id)).status_code == 200

    set_passcode(client, quiz_id, "second-code")
    assert student.get(start_route.format(quiz_id)).status_code == 302


def test_unpublished_quiz_is_hidden_from_students(app, make_quiz):
    quiz_id = make_quiz(published=False)
    student = as_student(app)
    assert student.get(f"/quizzes/{quiz_id}/enter").status_code == 404


def test_passcode_page_ignores_next_links_to_other_sites(app, login, client, make_quiz):
    quiz_id = make_quiz()
    login("instructor")
    set_passcode(client, quiz_id, "quiz123")
    student = as_student(app)
    response = student.post(f"/quizzes/{quiz_id}/enter?next=//evil.example", data={"passcode": "quiz123"})
    # the quiz page once it exists, the dashboard until then; never the other site
    assert response.headers["Location"] in ("/dashboard", f"/quizzes/{quiz_id}/take")


# ---------------------------------------------------------------- JSON API
def test_api_set_and_verify(app, client, make_quiz):
    quiz_id = make_quiz()
    token = client.post("/api/auth/login", json={"username": "instructor", "password": "pass123"}).get_json()["token"]
    auth = {"Authorization": f"Bearer {token}"}
    assert client.put(f"/api/quizzes/{quiz_id}/passcode", json={"passcode": "quiz123"}, headers=auth).get_json()["passcode"] == "set"
    assert client.put(f"/api/quizzes/{quiz_id}/passcode", json={"passcode": "ab"}, headers=auth).status_code == 400
    assert client.put("/api/quizzes/999/passcode", json={"passcode": "quiz123"}, headers=auth).status_code == 404

    student = as_student(app)
    assert student.post(f"/api/quizzes/{quiz_id}/passcode/verify", json={"passcode": "nope"}).status_code == 403
    assert student.post(f"/api/quizzes/{quiz_id}/passcode/verify", json={"passcode": "quiz123"}).get_json()["access"] == "granted"
    assert student.post("/api/quizzes/999/passcode/verify", json={"passcode": "x"}).status_code == 404


def test_api_start_needs_the_passcode(app, login, client, make_quiz, start_route):
    quiz_id = make_quiz()
    login("instructor")
    set_passcode(client, quiz_id, "quiz123")
    token = app.test_client().post("/api/auth/login", json={"username": "student", "password": "pass123"}).get_json()["token"]
    api = app.test_client()
    auth = {"Authorization": f"Bearer {token}"}

    missing = api.post(f"/api/test-start/{quiz_id}", headers=auth)
    assert (missing.status_code, missing.get_json()["message"]) == (403, "This quiz needs a passcode.")
    assert api.post(f"/api/test-start/{quiz_id}", json={"passcode": "bad1"}, headers=auth).get_json()["message"] == "Incorrect passcode."
    assert api.post(f"/api/test-start/{quiz_id}", json={"passcode": "quiz123"}, headers=auth).status_code == 200
    assert api.post(f"/api/test-start/{quiz_id}", headers={**auth, "X-Quiz-Passcode": "quiz123"}).status_code == 200


# ---------------------------------------------------------------- service
def test_service_rules(app, make_quiz):
    quiz_id = make_quiz()
    instructor = {"id": 2, "role": "instructor"}
    with app.app_context():
        service = QuizAccessService()
        assert service.check_passcode(quiz_id, "") is True  # open quiz
        service.set_passcode(instructor, quiz_id, "quiz123")
        assert service.requires_passcode(quiz_id)
        assert service.check_passcode(quiz_id, " quiz123 ") is True
        assert service.check_passcode(quiz_id, "QUIZ123") is False
        assert service.check_passcode(quiz_id, None) is False
        with pytest.raises(ValidationError):
            service.set_passcode(instructor, quiz_id, "123")
        with pytest.raises(ForbiddenError):
            service.set_passcode({"id": 3, "role": "student"}, quiz_id, "quiz123")
        with pytest.raises(NotFoundError):
            service.get_quiz(12345)


def test_deleting_a_quiz_deletes_its_passcode(app, make_quiz):
    quiz_id = make_quiz()
    with app.app_context():
        QuizAccessService().set_passcode({"id": 1, "role": "admin"}, quiz_id, "quiz123")
        db = get_db()
        db.execute("DELETE FROM quizzes WHERE id = ?", (quiz_id,))
        db.commit()
        assert db.execute("SELECT COUNT(*) FROM quiz_passcodes").fetchone()[0] == 0


def test_gate_reads_the_quiz_id_from_the_request_body(app, login, client, make_quiz):
    """Like today's POST /api/attempts, which sends {"quiz_id": ...} instead of a URL part."""

    @app.post("/api/test-start-body")
    @login_required
    @passcode_required
    def start_from_body():
        return {"started": True}

    quiz_id = make_quiz()
    login("instructor")
    set_passcode(client, quiz_id, "quiz123")
    student = as_student(app)
    assert student.post("/api/test-start-body", json={"quiz_id": quiz_id}).status_code == 403
    assert student.post("/api/test-start-body", json={"quiz_id": quiz_id, "passcode": "quiz123"}).status_code == 200
    assert student.post("/api/test-start-body", json={"quiz_id": "not-a-number"}).status_code == 200
    assert student.post("/api/test-start-body", json={}).status_code == 200


def test_other_instructors_get_403_on_the_settings_page_once_quizzes_have_owners(app, login, client, make_user, make_quiz):
    quiz_id = make_quiz()
    make_user("other_teacher", role="instructor")
    with app.app_context():
        db = get_db()
        ensure_owner_column(db)
        db.execute("UPDATE quizzes SET instructor_id = (SELECT id FROM users WHERE username = 'instructor')")
        db.commit()
    login("other_teacher")
    assert client.get(f"/quizzes/{quiz_id}/passcode").status_code == 403
