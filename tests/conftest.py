"""Shared pytest fixtures.

Every test gets a brand-new app from the Application Factory, built with the
"testing" config and its own SQLite file in pytest's tmp_path, so tests never
share data with each other or with the development database.
"""
import pytest

from quizapp import create_app


@pytest.fixture
def app(tmp_path):
    return create_app("testing", {"DATABASE_PATH": str(tmp_path / "test.db")})


@pytest.fixture
def client(app):
    return app.test_client()
