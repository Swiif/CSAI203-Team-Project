"""FR9, FR11-FR15, FR20 and NFR4 tested through the real Flask routes.

Fixtures expected from conftest.py: app, client, make_user, login, find_user.
"""
import json
import logging
import re
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock

import pytest

from quizapp.models import mailer
from quizapp.models.database import get_db
from quizapp.models.services.quiz_access_service import QuizAccessService

PASSWORD = "Passw0rd!"
CORRECT = {"Capital of France?": "Paris", "The sky is blue.": "True", "2 + 2 = ?": "4"}


def _iso(delta_hours: float) -> str:
    return (datetime.now(timezone.utc) + timedelta(hours=delta_hours)).isoformat(timespec="seconds")


def _query(app, sql, params=()):
    with app.app_context():
        return [dict(row) for row in get_db().execute(sql, params).fetchall()]


def _execute(app, sql, params=()):
    with app.app_context():
        db = get_db()
        db.execute(sql, params)
        db.commit()


def _set_passcode(app, quiz_id, admin_id):
    """Set a quiz passcode using the real QuizAccessService and a real admin user."""
    with app.app_context():
        QuizAccessService().set_passcode({"id": admin_id, "role": "admin"}, quiz_id, "secret")


def _unlock_passcode(client, quiz_id):
    """Unlock a passcode-protected quiz through the real /enter route."""
    response = client.post(f"/quizzes/{quiz_id}/enter", data={"passcode": "secret"})
    assert response.status_code in (200, 302)


def seed_quiz(app, instructor_id, *, start=-1, end=2, duration=30, published=1):
    """One quiz with 3 questions: MCQ(2) + true/false(3) + MCQ(5) = 10 points."""
    with app.app_context():
        db = get_db()
        quiz_id = db.execute(
            """INSERT INTO quizzes (title, start_time, end_time, is_published, total_points,
                                    instructor_id, duration_minutes)
               VALUES ('Demo Quiz', ?, ?, ?, 10, ?, ?)""",
            (_iso(start) if start is not None else None, _iso(end) if end is not None else None,
             published, instructor_id, duration),
        ).lastrowid
        rows = [
            ("Capital of France?", "mcq", json.dumps(["Paris", "Rome", "Madrid"]), "Paris", 2),
            ("The sky is blue.", "true_false", "[]", "True", 3),
            ("2 + 2 = ?", "mcq", json.dumps(["3", "4", "5"]), "4", 5),
        ]
        qids = []
        created_at = _iso(0)
        for prompt, q_type, options, correct, points in rows:
            qid = db.execute(
                """INSERT INTO questions (prompt, q_type, options_json, correct_answer, points, created_at)
                   VALUES (?,?,?,?,?,?)""",
                (prompt, q_type, options, correct, points, created_at),
            ).lastrowid
            db.execute("INSERT INTO quiz_questions (quiz_id, question_id, points) VALUES (?,?,?)",
                       (quiz_id, qid, points))
            qids.append(qid)
        db.commit()
    return {"id": quiz_id, "qids": qids}


@pytest.fixture
def world(app, make_user, find_user):
    make_user("prof", role="instructor", full_name="Prof Smith", password=PASSWORD)
    make_user("admin1", role="admin", password=PASSWORD)
    make_user("sara", role="student", full_name="Sara Ali", email="sara@test.local", password=PASSWORD)
    make_user("omar", role="student", full_name="Omar Zed", email="omar@test.local", password=PASSWORD)
    quiz = seed_quiz(app, find_user("prof").id)
    return {
        "quiz": quiz,
        "sara": find_user("sara").id,
        "omar": find_user("omar").id,
        "admin": find_user("admin1").id,
    }


@pytest.fixture
def sara(app, world):
    client = app.test_client()
    client.post("/login", data={"identifier": "sara", "password": PASSWORD})
    return client


@pytest.fixture
def omar(app, world):
    client = app.test_client()
    client.post("/login", data={"identifier": "omar", "password": PASSWORD})
    return client


@pytest.fixture
def prof(app, world):
    client = app.test_client()
    client.post("/login", data={"identifier": "prof", "password": PASSWORD})
    return client


def _start(client, quiz):
    return client.get(f"/quizzes/{quiz['id']}/take")


def _attempt(app, quiz, student_id):
    rows = _query(app, "SELECT * FROM attempts WHERE quiz_id = ? AND student_id = ?", (quiz["id"], student_id))
    return rows[0] if rows else None


def _answers(quiz, kind="correct"):
    q1, q2, q3 = quiz["qids"]
    if kind == "correct":
        return {str(q1): "Paris", str(q2): "True", str(q3): "4"}
    return {str(q1): "Rome", str(q2): "False", str(q3): "5"}


def _submit(client, attempt_id, answers, auto=False):
    return client.post(f"/attempts/{attempt_id}/submit", json={"answers": answers, "auto_submitted": auto})


def _config(response):
    html = response.get_data(as_text=True)
    return json.loads(re.search(r'id="exam-config">(.*?)</script>', html, re.S).group(1))


def _start_and_get_id(app, client, world):
    assert _start(client, world["quiz"]).status_code == 200
    return _attempt(app, world["quiz"], world["sara"])["id"]


def _age_attempt(app, attempt_id, hours):
    _execute(app, "UPDATE attempts SET started_at = ? WHERE id = ?", (_iso(-hours), attempt_id))


# ----------------------------------------------------------------------------- FR11
def test_my_quizzes_lists_open_quiz_with_start_link(sara, world):
    html = sara.get("/my-quizzes").get_data(as_text=True)
    assert "Demo Quiz" in html and f"/quizzes/{world['quiz']['id']}/take" in html and "Start" in html


def test_my_quizzes_shows_resume_for_started_quiz(sara, world):
    _start(sara, world["quiz"])
    assert "Resume" in sara.get("/my-quizzes").get_data(as_text=True)


def test_my_quizzes_hides_closed_and_unpublished_quizzes(app, sara, world, find_user):
    seed_quiz(app, find_user("prof").id, start=-5, end=-3)
    seed_quiz(app, find_user("prof").id, published=0)
    html = sara.get("/my-quizzes").get_data(as_text=True)
    assert html.count("/take") == 1  # only the original open quiz


def test_my_quizzes_shows_score_late_badge_and_results_link(app, sara, world):
    attempt_id = _start_and_get_id(app, sara, world)
    _age_attempt(app, attempt_id, 3)
    _submit(sara, attempt_id, _answers(world["quiz"]))
    html = " ".join(sara.get("/my-quizzes").get_data(as_text=True).split())
    assert "10 / 10" in html and "Late" in html and f"/results/{attempt_id}" in html


def test_my_quizzes_is_student_only(prof):
    assert prof.get("/my-quizzes").status_code == 403


def test_start_twice_resumes_the_same_attempt(app, sara, world):
    first = _start(sara, world["quiz"])
    second = _start(sara, world["quiz"])
    assert first.status_code == second.status_code == 200
    assert _config(first)["attempt_id"] == _config(second)["attempt_id"]
    assert len(_query(app, "SELECT id FROM attempts")) == 1


def test_take_page_sends_options_and_never_the_answer_key(sara, world):
    response = _start(sara, world["quiz"])
    html = response.get_data(as_text=True)
    for text in ("Paris", "Rome", "Madrid", "True", "False"):
        assert text in html
    assert "correct_answer" not in html and "correct" not in json.dumps(_config(response)).lower()


def test_take_page_remaining_time_comes_from_the_server(app, sara, world):
    seconds = _config(_start(sara, world["quiz"]))["remaining_seconds"]
    assert 1790 <= seconds <= 1800


def test_remaining_time_is_capped_by_quiz_end_time(app, sara, world, find_user):
    quiz = seed_quiz(app, find_user("prof").id, end=0.1, duration=120)
    assert _config(_start(sara, quiz))["remaining_seconds"] <= 360


def test_cannot_start_before_start_time(app, sara, find_user, world):
    quiz = seed_quiz(app, find_user("prof").id, start=2, end=4)
    response = _start(sara, quiz)
    assert response.status_code == 302
    assert "opens at" in sara.get("/my-quizzes").get_data(as_text=True)
    assert _attempt(app, quiz, world["sara"]) is None


def test_cannot_start_after_end_time(app, sara, find_user, world):
    quiz = seed_quiz(app, find_user("prof").id, start=-5, end=-1)
    assert _start(sara, quiz).status_code == 302
    assert "closed" in sara.get("/my-quizzes").get_data(as_text=True)
    assert _attempt(app, quiz, world["sara"]) is None


def test_unpublished_missing_and_instructor_cases(app, sara, prof, find_user, world):
    hidden = seed_quiz(app, find_user("prof").id, published=0)
    assert _start(sara, hidden).status_code == 302
    assert sara.get("/quizzes/9999/take").status_code == 404
    assert _start(prof, world["quiz"]).status_code == 403
    assert _attempt(app, world["quiz"], world["sara"]) is None


# ----------------------------------------------------------------------------- FR9
def test_passcode_gate_blocks_take_quiz_without_passcode(app, sara, world):
    _set_passcode(app, world["quiz"]["id"], world["admin"])
    response = _start(sara, world["quiz"])
    assert response.status_code in (302, 403)
    assert _attempt(app, world["quiz"], world["sara"]) is None


def test_passcode_gate_lets_the_student_in_after_unlocking(app, sara, world):
    _set_passcode(app, world["quiz"]["id"], world["admin"])
    _unlock_passcode(sara, world["quiz"]["id"])
    assert _start(sara, world["quiz"]).status_code == 200


# ----------------------------------------------------------------------------- FR12
def test_take_page_has_review_screen_with_confirm_and_return(sara, world):
    html = _start(sara, world["quiz"]).get_data(as_text=True)
    assert 'id="exam-review"' in html and "Confirm submit" in html and "Return to quiz" in html
    assert "Answered 0 of 3" in html


def test_submit_redirects_to_results_page_when_it_exists(app, sara, world):
    attempt_id = _start_and_get_id(app, sara, world)
    assert _submit(sara, attempt_id, _answers(world["quiz"])).get_json()["redirect"] == f"/results/{attempt_id}"


def test_second_submit_is_refused_with_409(app, sara, world):
    attempt_id = _start_and_get_id(app, sara, world)
    assert _submit(sara, attempt_id, _answers(world["quiz"])).status_code == 200
    again = _submit(sara, attempt_id, _answers(world["quiz"], "wrong"))
    assert again.status_code == 409
    assert _attempt(app, world["quiz"], world["sara"])["score"] == 10  # first result kept


def test_starting_again_after_submit_does_not_create_a_new_attempt(app, sara, world):
    attempt_id = _start_and_get_id(app, sara, world)
    _submit(sara, attempt_id, _answers(world["quiz"]))
    assert _start(sara, world["quiz"]).status_code == 302
    assert len(_query(app, "SELECT id FROM attempts")) == 1


def test_form_post_submit_works_and_second_form_post_flashes_error(app, sara, world):
    attempt_id = _start_and_get_id(app, sara, world)
    q1, q2, q3 = world["quiz"]["qids"]
    data = {f"q_{q1}": "Paris", f"q_{q2}": "True", f"q_{q3}": "4"}
    assert sara.post(f"/attempts/{attempt_id}/submit", data=data).status_code == 302
    assert _attempt(app, world["quiz"], world["sara"])["score"] == 10
    sara.post(f"/attempts/{attempt_id}/submit", data=data)
    assert "already submitted" in sara.get("/my-quizzes").get_data(as_text=True)


def test_another_student_cannot_submit_or_save_my_attempt(app, sara, omar, world):
    attempt_id = _start_and_get_id(app, sara, world)
    qid = world["quiz"]["qids"][0]
    assert _submit(omar, attempt_id, _answers(world["quiz"])).status_code == 403
    assert omar.post(f"/attempts/{attempt_id}/answers", json={"question_id": qid, "answer": "Paris"}).status_code == 403
    assert omar.post(f"/attempts/{attempt_id}/submit", data={}).status_code == 403
    assert _attempt(app, world["quiz"], world["sara"])["is_submitted"] == 0


def test_submit_unknown_attempt_is_404_and_instructor_is_403(sara, prof):
    assert _submit(sara, 9999, {}).status_code == 404
    assert _submit(prof, 1, {}).status_code == 403


# ----------------------------------------------------------------------------- FR13
def _submitted(app, sara, world, kind):
    attempt_id = _start_and_get_id(app, sara, world)
    assert _submit(sara, attempt_id, _answers(world["quiz"], kind) if kind else {}).status_code == 200
    return _attempt(app, world["quiz"], world["sara"])


def test_grading_all_correct_is_stored_in_one_go(app, sara, world):
    row = _submitted(app, sara, world, "correct")
    q1, q2, q3 = world["quiz"]["qids"]
    assert json.loads(row["marks_json"]) == {str(q1): 2, str(q2): 3, str(q3): 5}
    assert (row["score"], row["max_score"]) == (10, 10)
    assert (row["is_submitted"], row["is_late"], row["auto_submitted"]) == (1, 0, 0)
    assert row["submitted_at"] and json.loads(row["answers_json"]) == _answers(world["quiz"])


def test_grading_all_wrong_scores_zero(app, sara, world):
    row = _submitted(app, sara, world, "wrong")
    assert (row["score"], row["max_score"]) == (0, 10)


def test_grading_unanswered_scores_zero_and_keeps_all_marks(app, sara, world):
    row = _submitted(app, sara, world, None)
    assert row["score"] == 0 and len(json.loads(row["marks_json"])) == 3


def test_grading_uses_autosaved_answers_and_ignores_unknown_questions(app, sara, world):
    attempt_id = _start_and_get_id(app, sara, world)
    sara.post(f"/attempts/{attempt_id}/answers", json={"question_id": world["quiz"]["qids"][0], "answer": "Paris"})
    _submit(sara, attempt_id, {"99999": "x", str(world["quiz"]["qids"][1]): " true "})
    assert _attempt(app, world["quiz"], world["sara"])["score"] == 5


# ----------------------------------------------------------------------------- FR14
def _submitted_attempt_id(app, sara, world):
    return _submitted(app, sara, world, "wrong")["id"]


def test_grade_page_shows_student_answers_and_inputs(app, sara, prof, world):
    attempt_id = _submitted_attempt_id(app, sara, world)
    html = prof.get(f"/attempts/{attempt_id}/grade").get_data(as_text=True)
    assert "Sara Ali" in html and "Demo Quiz" in html and "Rome" in html and "Paris" in html
    assert f'name="mark_{world["quiz"]["qids"][0]}"' in html


def _grade(client, attempt_id, marks):
    return client.post(f"/attempts/{attempt_id}/grade", data={f"mark_{qid}": value for qid, value in marks.items()})


def test_valid_mark_adjustment_updates_marks_and_total(app, sara, prof, world):
    attempt_id = _submitted_attempt_id(app, sara, world)
    q1, q2, q3 = world["quiz"]["qids"]
    response = _grade(prof, attempt_id, {q1: "1.5", q2: "3", q3: "0"})
    assert response.status_code == 302
    row = _attempt(app, world["quiz"], world["sara"])
    assert json.loads(row["marks_json"]) == {str(q1): 1.5, str(q2): 3, str(q3): 0}
    assert row["score"] == 4.5 and row["max_score"] == 10
    assert "New total: 4.5" in prof.get(f"/attempts/{attempt_id}/grade").get_data(as_text=True)


def test_admin_can_adjust_marks_too(app, sara, world):
    attempt_id = _submitted_attempt_id(app, sara, world)
    admin = app.test_client()
    admin.post("/login", data={"identifier": "admin1", "password": PASSWORD})
    assert _grade(admin, attempt_id, {world["quiz"]["qids"][0]: "2"}).status_code == 302
    assert _attempt(app, world["quiz"], world["sara"])["score"] == 2


@pytest.mark.parametrize("bad", ["abc", "-1", "2.01", "", "nan"])
def test_invalid_marks_are_rejected_never_500(app, sara, prof, world, bad):
    attempt_id = _submitted_attempt_id(app, sara, world)
    q1 = world["quiz"]["qids"][0]  # worth 2 points
    response = _grade(prof, attempt_id, {q1: bad})
    assert response.status_code == 400
    assert "Question 1" in response.get_data(as_text=True)
    assert _attempt(app, world["quiz"], world["sara"])["score"] == 0  # nothing changed


def test_one_bad_mark_rejects_the_whole_save(app, sara, prof, world):
    attempt_id = _submitted_attempt_id(app, sara, world)
    q1, q2, _ = world["quiz"]["qids"]
    assert _grade(prof, attempt_id, {q1: "1", q2: "99"}).status_code == 400
    assert _attempt(app, world["quiz"], world["sara"])["score"] == 0


def test_students_get_403_on_the_grade_page(app, sara, omar, world):
    attempt_id = _submitted_attempt_id(app, sara, world)
    assert sara.get(f"/attempts/{attempt_id}/grade").status_code == 403
    assert omar.post(f"/attempts/{attempt_id}/grade", data={}).status_code == 403


def test_grade_page_404_and_unsubmitted_attempt_is_refused(app, sara, prof, world):
    assert prof.get("/attempts/9999/grade").status_code == 404
    assert prof.post("/attempts/9999/grade", data={}).status_code == 404
    attempt_id = _start_and_get_id(app, sara, world)
    assert _grade(prof, attempt_id, {world["quiz"]["qids"][0]: "1"}).status_code == 400


# ----------------------------------------------------------------------------- FR15
def test_manual_submit_is_not_late_and_not_auto(app, sara, world):
    row = _submitted(app, sara, world, "correct")
    assert (row["is_late"], row["auto_submitted"]) == (0, 0)


def test_auto_submit_flag_is_stored_and_not_late_within_grace(app, sara, world):
    attempt_id = _start_and_get_id(app, sara, world)
    _execute(app, "UPDATE attempts SET started_at = ? WHERE id = ?",
             (_iso(-0.5 - 3 / 3600), attempt_id))  # deadline passed 3 seconds ago
    assert _submit(sara, attempt_id, _answers(world["quiz"]), auto=True).status_code == 200
    row = _attempt(app, world["quiz"], world["sara"])
    assert row["auto_submitted"] == 1 and row["is_late"] == 0


def test_submission_after_the_deadline_is_graded_and_marked_late(app, sara, world):
    attempt_id = _start_and_get_id(app, sara, world)
    _age_attempt(app, attempt_id, 3)
    assert _submit(sara, attempt_id, _answers(world["quiz"]), auto=True).get_json()["is_late"] is True
    row = _attempt(app, world["quiz"], world["sara"])
    assert (row["is_late"], row["auto_submitted"], row["score"]) == (1, 1, 10)


def test_quiz_end_time_also_makes_a_submission_late(app, sara, world):
    attempt_id = _start_and_get_id(app, sara, world)
    _execute(app, "UPDATE quizzes SET end_time = ? WHERE id = ?", (_iso(-1), world["quiz"]["id"]))
    _submit(sara, attempt_id, _answers(world["quiz"]))
    assert _attempt(app, world["quiz"], world["sara"])["is_late"] == 1


def test_resuming_after_the_deadline_shows_zero_seconds_left(app, sara, world):
    attempt_id = _start_and_get_id(app, sara, world)
    _age_attempt(app, attempt_id, 3)
    assert _config(_start(sara, world["quiz"]))["remaining_seconds"] == 0


def test_autosave_after_the_deadline_is_refused(app, sara, world):
    attempt_id = _start_and_get_id(app, sara, world)
    _age_attempt(app, attempt_id, 3)
    response = sara.post(f"/attempts/{attempt_id}/answers",
                         json={"question_id": world["quiz"]["qids"][0], "answer": "Paris"})
    assert response.status_code == 409
    assert json.loads(_attempt(app, world["quiz"], world["sara"])["answers_json"]) == {}


# ----------------------------------------------------------------------------- FR20
@pytest.fixture
def smtp(monkeypatch):
    for key, value in {"MAIL_SERVER": "smtp.test.local", "MAIL_PORT": "587", "MAIL_USERNAME": "mailer",
                       "MAIL_PASSWORD": "fake-password", "MAIL_FROM": "quiz@test.local"}.items():
        monkeypatch.setenv(key, value)
    smtp_class = MagicMock()
    monkeypatch.setattr(mailer.smtplib, "SMTP", smtp_class)
    return smtp_class.return_value.__enter__.return_value


def test_confirmation_email_is_sent_after_submission(app, sara, world, smtp):
    attempt_id = _start_and_get_id(app, sara, world)
    _submit(sara, attempt_id, _answers(world["quiz"]))
    smtp.send_message.assert_called_once()
    message = smtp.send_message.call_args.args[0]
    assert message["To"] == "sara@test.local" and "Demo Quiz" in message["Subject"]
    assert "10 / 10" in message.get_content()


def test_submission_is_kept_and_email_logged_when_mail_is_not_configured(app, sara, world, monkeypatch, caplog):
    for key in ("MAIL_SERVER", "MAIL_PORT", "MAIL_USERNAME", "MAIL_PASSWORD", "MAIL_FROM"):
        monkeypatch.delenv(key, raising=False)
    caplog.set_level(logging.INFO)
    attempt_id = _start_and_get_id(app, sara, world)
    assert _submit(sara, attempt_id, _answers(world["quiz"])).status_code == 200
    assert _attempt(app, world["quiz"], world["sara"])["is_submitted"] == 1
    assert "Mail is not configured" in caplog.text


def test_submission_is_kept_when_smtp_fails(app, sara, world, smtp):
    smtp.send_message.side_effect = OSError("connection lost")
    attempt_id = _start_and_get_id(app, sara, world)
    assert _submit(sara, attempt_id, _answers(world["quiz"])).status_code == 200
    assert _attempt(app, world["quiz"], world["sara"])["score"] == 10


# ----------------------------------------------------------------------------- NFR4
def test_autosave_stores_the_answer_and_a_reload_shows_it_checked(app, sara, world):
    attempt_id = _start_and_get_id(app, sara, world)
    qid = world["quiz"]["qids"][0]
    response = sara.post(f"/attempts/{attempt_id}/answers", json={"question_id": qid, "answer": "Rome"})
    assert response.status_code == 200 and response.get_json()["saved"] is True
    assert json.loads(_attempt(app, world["quiz"], world["sara"])["answers_json"]) == {str(qid): "Rome"}
    page = _start(sara, world["quiz"])
    assert _config(page)["saved_answers"] == {str(qid): "Rome"}
    assert re.search(r'value="Rome"\s+checked', page.get_data(as_text=True))


def test_autosave_overwrites_and_keeps_other_answers(app, sara, world):
    attempt_id = _start_and_get_id(app, sara, world)
    q1, q2, _ = world["quiz"]["qids"]
    for qid, answer in ((q1, "Rome"), (q2, "True"), (q1, "Paris")):
        sara.post(f"/attempts/{attempt_id}/answers", json={"question_id": qid, "answer": answer})
    assert json.loads(_attempt(app, world["quiz"], world["sara"])["answers_json"]) == {str(q1): "Paris", str(q2): "True"}


@pytest.mark.parametrize("payload", [
    {"question_id": 99999, "answer": "Paris"},
    {"question_id": "x", "answer": "Paris"},
    {"question_id": True, "answer": "Paris"},
    {"answer": "Paris"},
    {"question_id": 0, "answer": 5},
])
def test_autosave_rejects_bad_payloads(app, sara, world, payload):
    attempt_id = _start_and_get_id(app, sara, world)
    assert sara.post(f"/attempts/{attempt_id}/answers", json=payload).status_code == 400


def test_autosave_rejects_choice_that_is_not_an_option_and_non_json(app, sara, world):
    attempt_id = _start_and_get_id(app, sara, world)
    qid = world["quiz"]["qids"][0]
    assert sara.post(f"/attempts/{attempt_id}/answers", json={"question_id": qid, "answer": "Berlin"}).status_code == 400
    assert sara.post(f"/attempts/{attempt_id}/answers", data="nope").status_code == 400


def test_autosave_after_submit_is_refused_and_unknown_attempt_is_404(app, sara, world):
    attempt_id = _start_and_get_id(app, sara, world)
    _submit(sara, attempt_id, _answers(world["quiz"]))
    qid = world["quiz"]["qids"][0]
    assert sara.post(f"/attempts/{attempt_id}/answers", json={"question_id": qid, "answer": "Rome"}).status_code == 409
    assert sara.post("/attempts/9999/answers", json={"question_id": qid, "answer": "Rome"}).status_code == 404


def test_page_script_and_config_are_wired(sara, world):
    response = _start(sara, world["quiz"])
    config = _config(response)
    assert config["save_url"].endswith("/answers") and config["submit_url"].endswith("/submit")
    assert "js/take_quiz.js" in response.get_data(as_text=True)
    assert sara.get("/static/js/take_quiz.js").status_code == 200


# ---- FR24: grading policy --------------------------------------------------
def _policy(client, world, value):
    return client.post(f"/quizzes/{world['quiz']['id']}/grading", data={"policy": value}, follow_redirects=True)


def test_owner_turns_on_negative_marking_and_students_see_it(prof, sara, world):
    assert b"Grading policy saved." in _policy(prof, world, "negative").data
    assert b"Negative marking is on" in _start(sara, world["quiz"]).data


def test_negative_marking_is_used_when_a_student_submits(app, prof, sara, world):
    _policy(prof, world, "negative")
    attempt_id = _start_and_get_id(app, sara, world)
    q1, q2, q3 = world["quiz"]["qids"]
    _submit(sara, attempt_id, {str(q1): "Rome", str(q2): "True", str(q3): "4"})
    assert _attempt(app, world["quiz"], world["sara"])["score"] == 7.5  # 3 + 5 - 25% of 2


def test_policy_cannot_change_after_a_submission(app, prof, sara, world):
    attempt_id = _start_and_get_id(app, sara, world)
    _submit(sara, attempt_id, _answers(world["quiz"]))
    assert _policy(prof, world, "negative").status_code == 409


def test_only_the_quiz_owner_or_an_admin_can_set_the_policy(app, sara, world, make_user):
    make_user("other", role="instructor", password=PASSWORD)
    other = app.test_client()
    other.post("/login", data={"identifier": "other", "password": PASSWORD})
    assert _policy(other, world, "negative").status_code == 403
    assert _policy(sara, world, "negative").status_code == 403


def test_unknown_policy_is_refused(prof, world):
    assert _policy(prof, world, "double").status_code >= 400
