"""FR25 account lockout after repeated wrong passwords, end to end."""
from datetime import timedelta

from quizapp.models.database import now_utc
from quizapp.models.repositories.user_repository import UserRepository


def fail(login, times, username="student"):
    response = None
    for _ in range(times):
        response = login(username, "wrong-password")
    return response.get_data(as_text=True)


def test_warning_shows_how_many_attempts_are_left(login):
    assert "2 attempts left" in fail(login, 3)
    assert "1 attempt left" in fail(login, 1)


def test_fifth_failure_locks_the_account(login):
    assert "locked until" in fail(login, 5)


def test_correct_password_is_refused_while_locked(login):
    fail(login, 5)
    response = login("student")
    assert response.status_code == 200
    assert "locked until" in response.get_data(as_text=True)


def test_account_opens_again_after_the_lock_time(app, login, find_user):
    fail(login, 5)
    with app.app_context():
        repo = UserRepository()
        repo.record_failed_login(find_user("student").id, 0, now_utc() - timedelta(seconds=1))

    assert login("student").headers["Location"] == "/dashboard"
    assert find_user("student").failed_login_attempts == 0


def test_successful_login_resets_the_count(login, client, find_user):
    fail(login, 3)
    login("student")
    assert find_user("student").failed_login_attempts == 0
    client.post("/logout")
    assert "locked until" not in fail(login, 4)


def test_unknown_usernames_do_not_lock_anything(login, find_user):
    fail(login, 6, username="ghost")
    assert find_user("student").locked_until is None


def test_api_login_reports_a_locked_account(client, login):
    fail(login, 5)
    response = client.post("/api/auth/login", json={"username": "student", "password": "pass123"})
    assert response.status_code == 423
    assert "locked until" in response.get_json()["message"]
