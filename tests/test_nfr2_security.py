"""NFR2 Security, verified automatically.

SRS NFR2: passwords are hashed before they are stored, and unauthorized page
access is blocked by role checks. Test: send requests to protected endpoints
from a signed-out session. Success: 100% of them are sent to /login (web) or
refused with 401 (JSON API), with no credentials exposed.

The route test walks app.url_map, so every new route a teammate adds is
checked automatically.
"""
import pytest
from flask import url_for

from quizapp.models.database import DEMO_PASSWORD, get_db

# Pages and API calls that must work without signing in.
PUBLIC_ENDPOINTS = {
    "static",
    "auth.index",
    "auth.login",
    "auth.register",
    "auth.health",
    "auth.api_login",
    "auth.api_register",
}


def protected_requests(app):
    with app.test_request_context():
        for rule in app.url_map.iter_rules():
            if rule.endpoint in PUBLIC_ENDPOINTS:
                continue
            url = url_for(rule.endpoint, **{name: 1 for name in rule.arguments})
            for method in sorted(rule.methods - {"HEAD", "OPTIONS"}):
                yield rule.endpoint, method, url


def test_there_are_protected_routes_to_check(app):
    assert len(list(protected_requests(app))) >= 10


def test_every_protected_route_refuses_a_signed_out_visitor(app):
    client = app.test_client()
    failures = []
    for endpoint, method, url in protected_requests(app):
        response = client.open(url, method=method)
        if url.startswith("/api/"):
            ok = response.status_code == 401
        else:
            ok = response.status_code == 302 and response.headers["Location"].startswith("/login")
        if not ok:
            failures.append(f"{method} {url} ({endpoint}) -> {response.status_code}")
    assert failures == [], "Routes reachable without signing in:\n" + "\n".join(failures)


def test_passwords_are_stored_as_salted_hashes(app):
    with app.app_context():
        hashes = [row[0] for row in get_db().execute("SELECT password_hash FROM users")]
    assert hashes
    for stored in hashes:
        assert stored != DEMO_PASSWORD
        assert stored.startswith(("scrypt:", "pbkdf2:"))
    assert len(set(hashes)) == len(hashes), "same password must give different hashes (salt)"


def test_api_responses_never_contain_password_hashes(client):
    login = client.post("/api/auth/login", json={"username": "student", "password": DEMO_PASSWORD})
    token = login.get_json()["token"]
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    registered = client.post("/api/auth/register", json={"username": "newbie", "password": "secret1"})
    for response in (login, me, registered):
        body = response.get_data(as_text=True)
        assert "password" not in body
        assert "scrypt:" not in body and "pbkdf2:" not in body


def test_failed_login_page_does_not_echo_the_password(client):
    page = client.post("/login", data={"identifier": "student", "password": "Secret-Typed-Password"}).get_data(as_text=True)
    assert "Secret-Typed-Password" not in page


def test_session_cookie_is_http_only_and_same_site(client):
    response = client.post("/login", data={"identifier": "student", "password": DEMO_PASSWORD})
    cookie = response.headers["Set-Cookie"]
    assert "HttpOnly" in cookie
    assert "SameSite=Lax" in cookie


@pytest.mark.parametrize("identifier", ["' OR '1'='1", "student' --", "student'; DROP TABLE users; --"])
def test_sql_injection_in_login_does_not_sign_in(app, client, identifier):
    page = client.post("/login", data={"identifier": identifier, "password": "anything"}).get_data(as_text=True)
    assert "Invalid username/email or password." in page
    with app.app_context():
        assert get_db().execute("SELECT COUNT(*) FROM users").fetchone()[0] == 3


def test_students_cannot_open_admin_pages(client):
    client.post("/login", data={"identifier": "student", "password": DEMO_PASSWORD})
    assert client.get("/admin/users").status_code == 403
