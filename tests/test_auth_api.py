"""JSON auth API used by the desktop client, and the shared access decorators."""


def test_register_login_and_me_with_a_token(client):
    created = client.post("/api/auth/register", json={"name": "Api User", "username": "apiuser", "password": "secret1", "role": "instructor"})
    assert created.status_code == 201
    token = created.get_json()["token"]

    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.get_json()["user"]["full_name"] == "Api User"

    login = client.post("/api/auth/login", json={"username": "apiuser", "password": "secret1"})
    assert login.status_code == 200
    assert login.get_json()["token"] == token


def test_api_errors(client):
    assert client.post("/api/auth/register", json={"username": "x", "password": "secret1"}).status_code == 400
    assert client.post("/api/auth/register", json={"username": "student", "password": "secret1"}).status_code == 409
    assert client.post("/api/auth/login", json={"username": "student", "password": "nope"}).status_code == 401
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/auth/me", headers={"Authorization": "Bearer tok-unknown"}).status_code == 401


def test_disabled_account_api_login_is_forbidden_and_token_stops_working(client, app, find_user):
    token = client.post("/api/auth/login", json={"username": "student", "password": "pass123"}).get_json()["token"]

    admin = app.test_client()
    admin.post("/login", data={"identifier": "admin", "password": "pass123"})
    admin.post(f"/admin/users/{find_user('student').id}/active", data={"active": "0"})

    assert client.post("/api/auth/login", json={"username": "student", "password": "pass123"}).status_code == 403
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_login_required_accepts_a_token_or_a_web_session(app, client, login):
    from quizapp.controllers.decorators import login_required

    @app.get("/api/members-only")
    @login_required
    def members_only():
        return {"ok": True}

    token = client.post("/api/auth/login", json={"username": "instructor", "password": "pass123"}).get_json()["token"]
    assert client.get("/api/members-only", headers={"Authorization": f"Bearer {token}"}).status_code == 200

    login("instructor")
    assert client.get("/api/members-only").status_code == 200


def test_api_403_for_wrong_role_is_json(app, client):
    from quizapp.controllers.decorators import role_required

    @app.get("/api/only-admins")
    @role_required("admin")
    def only_admins():
        return {"ok": True}

    token = client.post("/api/auth/login", json={"username": "student", "password": "pass123"}).get_json()["token"]
    response = client.get("/api/only-admins", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 403
    assert response.get_json()["message"] == "You do not have permission to do that."
