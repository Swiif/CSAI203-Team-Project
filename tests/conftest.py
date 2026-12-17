"""Shared pytest fixtures.

Every test gets a brand-new app from the Application Factory, built with the
"testing" config and its own SQLite file in pytest's tmp_path, so tests never
share data with each other or with the development database.
Demo accounts (admin, instructor, student; password pass123) are seeded.
"""
import pytest

from quizapp import create_app
from quizapp.models.database import DEMO_PASSWORD, hash_password
from quizapp.models.repositories.user_repository import UserRepository


@pytest.fixture
def app(tmp_path):
    return create_app("testing", {"DATABASE_PATH": str(tmp_path / "test.db")})


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def login(client):
    """Sign in through the real /login form."""

    def _login(identifier, password=DEMO_PASSWORD, follow_redirects=False):
        return client.post(
            "/login",
            data={"identifier": identifier, "password": password},
            follow_redirects=follow_redirects,
        )

    return _login


@pytest.fixture
def make_user(app):
    """Insert a user directly through the repository and return the User entity."""

    def _make(username, role="student", password=DEMO_PASSWORD, full_name="", email=None):
        with app.app_context():
            return UserRepository().create(username, hash_password(password), role, full_name, email)

    return _make


@pytest.fixture
def find_user(app):
    def _find(username):
        with app.app_context():
            return UserRepository().find_by_login(username)

    return _find
