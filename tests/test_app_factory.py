"""Bonus 1A + 1B: Application Factory and Blueprint registration."""
import pytest

from quizapp import create_app


def test_testing_config_uses_given_isolated_database(app, tmp_path):
    assert app.config["TESTING"] is True
    assert app.config["CONFIG_NAME"] == "testing"
    assert app.config["DATABASE_PATH"] == str(tmp_path / "test.db")


def test_testing_config_without_path_creates_a_temporary_database():
    app = create_app("testing")
    assert "quizapp-test-" in app.config["DATABASE_PATH"]


def test_development_config_turns_debug_on(tmp_path):
    app = create_app("development", {"DATABASE_PATH": str(tmp_path / "dev.db")})
    assert app.config["DEBUG"] is True
    assert app.config["TESTING"] is False


def test_unknown_config_name_is_rejected():
    with pytest.raises(ValueError, match="Unknown config"):
        create_app("staging")


def test_production_refuses_to_start_without_a_secret_key(tmp_path):
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        create_app("production", {"DATABASE_PATH": str(tmp_path / "prod.db")})


def test_production_starts_with_a_secret_key(tmp_path):
    app = create_app("production", {"DATABASE_PATH": str(tmp_path / "prod.db"), "SECRET_KEY": "a-real-secret"})
    assert app.config["DEBUG"] is False


def test_two_apps_do_not_share_state(tmp_path):
    first = create_app("testing", {"DATABASE_PATH": str(tmp_path / "one.db")}).test_client()
    second = create_app("testing", {"DATABASE_PATH": str(tmp_path / "two.db")}).test_client()

    created = first.post("/api/auth/register", json={"username": "only-in-first", "password": "secret1"})
    assert created.status_code == 201

    assert first.post("/api/auth/login", json={"username": "only-in-first", "password": "secret1"}).status_code == 200
    assert second.post("/api/auth/login", json={"username": "only-in-first", "password": "secret1"}).status_code == 401


def test_every_domain_has_its_own_blueprint(app):
    assert {"auth", "questions", "quizzes", "submissions"} <= set(app.blueprints)


def test_health_route_comes_from_the_auth_blueprint(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.get_json() == {"status": "ok"}


def test_unknown_api_route_returns_json_404(client):
    response = client.get("/api/does-not-exist")
    assert response.status_code == 404
    assert response.get_json()["message"] == "Not found."
