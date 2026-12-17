"""Bonus 1C: UserRepository is the only code that runs SQL on the users table."""
from datetime import datetime, timedelta, timezone

import pytest

from quizapp.models.entities.user import User
from quizapp.models.repositories.user_repository import UserRepository


@pytest.fixture
def repo(app):
    with app.app_context():
        yield UserRepository()


def test_create_returns_a_user_entity_with_safe_defaults(repo):
    user = repo.create("maya", "hash", "student", "Maya Adel", "maya@uni.edu")
    assert isinstance(user, User)
    assert (user.username, user.role, user.full_name, user.email) == ("maya", "student", "Maya Adel", "maya@uni.edu")
    assert user.is_active is True
    assert user.failed_login_attempts == 0
    assert user.locked_until is None


def test_find_by_login_matches_username_or_email_ignoring_case(repo):
    created = repo.create("Omar", "hash", "student", email="omar@uni.edu")
    assert repo.find_by_login("omar").id == created.id
    assert repo.find_by_login("OMAR@UNI.EDU").id == created.id
    assert repo.find_by_login("nobody") is None


def test_list_users_filters_by_search_text_and_role(repo):
    repo.create("lina", "hash", "student", "Lina Samir")
    repo.create("karim", "hash", "instructor", "Karim Fathy")
    assert [u.username for u in repo.list_users(search="samir")] == ["lina"]
    assert [u.username for u in repo.list_users(role="instructor")] == ["instructor", "karim"]
    assert len(repo.list_users()) == 5  # 3 demo accounts + 2 new


def test_role_and_active_flag_updates(repo):
    user = repo.create("nada", "hash", "student")
    repo.update_role(user.id, "admin")
    assert repo.count_active_admins() == 2
    repo.set_active(user.id, False)
    assert repo.find_by_id(user.id).is_active is False
    assert repo.count_active_admins() == 1


def test_failed_login_counter_and_lock_round_trip(repo):
    user = repo.create("yara", "hash", "student")
    until = datetime(2030, 1, 1, 12, 0, tzinfo=timezone.utc)
    repo.record_failed_login(user.id, 0, until)
    stored = repo.find_by_id(user.id)
    assert stored.locked_until == until
    assert stored.is_locked(until - timedelta(minutes=1)) is True
    assert stored.is_locked(until + timedelta(minutes=1)) is False

    repo.clear_login_failures(user.id)
    assert repo.find_by_id(user.id).locked_until is None


def test_token_lookup(repo):
    user = repo.create("tamer", "hash", "student")
    repo.set_token(user.id, "tok-123")
    assert repo.find_by_token("tok-123").id == user.id
    assert repo.find_by_token("tok-unknown") is None


def test_base_repository_count_and_exists(repo):
    assert repo.count() == 3
    created = repo.create("sara", "hash", "student")
    assert repo.count() == 4
    assert repo.exists(created.id) is True
    assert repo.exists(99999) is False
