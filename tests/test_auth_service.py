"""AuthService rules (FR1, FR5, FR25) tested with a fake clock, so no waiting is needed."""
from datetime import datetime, timedelta, timezone

import pytest

from quizapp.models.services.auth_service import AuthService
from quizapp.models.services.errors import ConflictError, ValidationError


class FakeClock:
    def __init__(self):
        self.now = datetime(2026, 12, 1, 9, 0, tzinfo=timezone.utc)

    def __call__(self):
        return self.now

    def advance(self, **delta):
        self.now += timedelta(**delta)


@pytest.fixture
def clock():
    return FakeClock()


@pytest.fixture
def service(app, clock):
    with app.app_context():
        yield AuthService(clock=clock)


@pytest.mark.parametrize(
    "kwargs, error",
    [
        ({"username": "ab"}, "Username must be 3-30"),
        ({"username": "has space"}, "Username must be 3-30"),
        ({"password": "12345"}, "at least 6"),
        ({"role": "admin"}, "Choose Student or Instructor"),
        ({"email": "not-an-email"}, "valid email"),
    ],
)
def test_register_rejects_bad_input(service, kwargs, error):
    data = {"username": "newuser", "password": "secret1", "role": "student", "email": ""}
    data.update(kwargs)
    with pytest.raises(ValidationError, match=error):
        service.register(**data)


def test_register_rejects_taken_username_and_email(service):
    service.register("first", "secret1", "student", email="first@uni.edu")
    with pytest.raises(ConflictError, match="username"):
        service.register("FIRST", "secret1", "student")
    with pytest.raises(ConflictError, match="email"):
        service.register("second", "secret1", "student", email="First@uni.edu")


def test_login_with_username_or_email(service):
    service.register("hana", "secret1", "student", email="hana@uni.edu")
    assert service.login("hana", "secret1").ok
    assert service.login("HANA@uni.edu", "secret1").ok
    assert service.login("hana", "wrong").status == "invalid"
    assert service.login("ghost", "secret1").status == "invalid"


def test_fifth_wrong_password_locks_the_account_for_the_configured_time(service, clock):
    for expected_left in (4, 3, 2, 1):
        result = service.login("student", "wrong")
        assert (result.status, result.attempts_left) == ("invalid", expected_left)

    result = service.login("student", "wrong")
    assert result.status == "locked"
    assert result.locked_until == clock.now + timedelta(minutes=15)


def test_locked_account_refuses_even_the_right_password_until_the_lock_ends(service, clock):
    for _ in range(5):
        service.login("student", "wrong")

    clock.advance(minutes=14)
    assert service.login("student", "pass123").status == "locked"

    clock.advance(minutes=2)
    result = service.login("student", "pass123")
    assert result.ok
    assert result.user.failed_login_attempts == 0
    assert result.user.locked_until is None


def test_successful_login_resets_the_failure_counter(service):
    for _ in range(3):
        service.login("student", "wrong")
    assert service.login("student", "pass123").ok
    assert service.login("student", "wrong").attempts_left == 4


def test_disabled_account_cannot_sign_in(service):
    user = service.users.find_by_login("student")
    service.users.set_active(user.id, False)
    assert service.login("student", "pass123").status == "disabled"
    assert service.login("student", "wrong").status == "invalid"


def test_issue_token_reuses_an_existing_token(service):
    user = service.users.find_by_login("student")
    token = service.issue_token(user)
    assert token.startswith("tok-")
    assert service.issue_token(service.users.find_by_id(user.id)) == token
    assert service.user_for_token(token).id == user.id
    assert service.user_for_token("") is None


def test_change_password_rules(service):
    user_id = service.users.find_by_login("student").id
    with pytest.raises(ValidationError, match="current password is incorrect"):
        service.change_password(user_id, "wrong", "newpass1", "newpass1")
    with pytest.raises(ValidationError, match="do not match"):
        service.change_password(user_id, "pass123", "newpass1", "newpass2")
    with pytest.raises(ValidationError, match="different"):
        service.change_password(user_id, "pass123", "pass123", "pass123")
    with pytest.raises(ValidationError, match="at least 6"):
        service.change_password(user_id, "pass123", "abc", "abc")

    service.change_password(user_id, "pass123", "newpass1", "newpass1")
    assert service.login("student", "newpass1").ok
    assert service.login("student", "pass123").status == "invalid"
