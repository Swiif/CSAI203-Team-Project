"""FR21 admin user & role management, end to end."""
from datetime import timedelta

import pytest

from quizapp.models.database import now_utc
from quizapp.models.repositories.user_repository import UserRepository
from quizapp.models.services.errors import NotFoundError, ValidationError
from quizapp.models.services.user_admin_service import UserAdminService


@pytest.fixture
def as_admin(login):
    login("admin")


@pytest.mark.parametrize("username", ["student", "instructor"])
def test_non_admins_get_403(login, client, username):
    login(username)
    response = client.get("/admin/users")
    assert response.status_code == 403
    assert b"Not allowed" in response.data


def test_admin_sees_every_account(as_admin, client):
    page = client.get("/admin/users").get_data(as_text=True)
    for name in ("System Admin", "Demo Instructor", "Demo Student"):
        assert name in page


def test_search_and_role_filters(as_admin, client, make_user):
    make_user("lina", full_name="Lina Samir")
    page = client.get("/admin/users?q=samir").get_data(as_text=True)
    assert "Lina Samir" in page and "Demo Student" not in page

    page = client.get("/admin/users?role=instructor").get_data(as_text=True)
    assert "Demo Instructor" in page and "Demo Student" not in page

    assert "No users match" in client.get("/admin/users?q=zzz").get_data(as_text=True)


def test_admin_changes_a_role(as_admin, client, find_user):
    student = find_user("student")
    response = client.post(f"/admin/users/{student.id}/role", data={"role": "instructor"}, follow_redirects=True)
    assert "student is now instructor." in response.get_data(as_text=True)
    assert find_user("student").role == "instructor"


def test_unknown_role_is_rejected(as_admin, client, find_user):
    student = find_user("student")
    response = client.post(f"/admin/users/{student.id}/role", data={"role": "superuser"}, follow_redirects=True)
    assert "Unknown role." in response.get_data(as_text=True)
    assert find_user("student").role == "student"


def test_admin_cannot_change_own_role_or_disable_self(as_admin, client, find_user):
    admin = find_user("admin")
    page = client.post(f"/admin/users/{admin.id}/role", data={"role": "student"}, follow_redirects=True).get_data(as_text=True)
    assert "You cannot change your own role." in page
    page = client.post(f"/admin/users/{admin.id}/active", data={"active": "0"}, follow_redirects=True).get_data(as_text=True)
    assert "You cannot disable your own account." in page
    assert find_user("admin").is_active


def test_disabled_user_cannot_sign_in_until_enabled(as_admin, client, find_user, app):
    student = find_user("student")
    client.post(f"/admin/users/{student.id}/active", data={"active": "0"})
    client.post("/logout")

    response = client.post("/login", data={"identifier": "student", "password": "pass123"})
    assert "This account has been disabled." in response.get_data(as_text=True)

    client.post("/login", data={"identifier": "admin", "password": "pass123"})
    client.post(f"/admin/users/{student.id}/active", data={"active": "1"})
    client.post("/logout")
    assert client.post("/login", data={"identifier": "student", "password": "pass123"}).status_code == 302


def test_disabling_ends_an_open_session(app, find_user):
    student_browser = app.test_client()
    student_browser.post("/login", data={"identifier": "student", "password": "pass123"})
    assert student_browser.get("/dashboard").status_code == 200

    admin_browser = app.test_client()
    admin_browser.post("/login", data={"identifier": "admin", "password": "pass123"})
    admin_browser.post(f"/admin/users/{find_user('student').id}/active", data={"active": "0"})

    assert student_browser.get("/dashboard").status_code == 302


def test_admin_unlocks_a_locked_account(as_admin, client, app, find_user):
    student = find_user("student")
    with app.app_context():
        UserRepository().record_failed_login(student.id, 0, now_utc() + timedelta(minutes=10))
    assert "Locked until" in client.get("/admin/users").get_data(as_text=True)

    response = client.post(f"/admin/users/{student.id}/unlock", follow_redirects=True)
    assert "student has been unlocked." in response.get_data(as_text=True)
    assert find_user("student").locked_until is None


def test_filters_are_kept_after_an_action(as_admin, client, find_user):
    student = find_user("student")
    response = client.post(f"/admin/users/{student.id}/unlock", data={"q": "demo", "filter_role": "student"})
    assert response.headers["Location"] == "/admin/users?q=demo&role=student"


def test_service_keeps_at_least_one_active_admin(app, find_user):
    admin = find_user("admin")
    with app.app_context():
        service = UserAdminService()
        with pytest.raises(ValidationError, match="At least one active admin"):
            service.change_role(admin_id=999, user_id=admin.id, new_role="student")
        with pytest.raises(ValidationError, match="At least one active admin"):
            service.set_active(admin_id=999, user_id=admin.id, active=False)
        with pytest.raises(NotFoundError):
            service.unlock(12345)


def test_admin_can_demote_another_admin_when_two_exist(as_admin, client, make_user, find_user):
    second = make_user("admin2", role="admin")
    client.post(f"/admin/users/{second.id}/role", data={"role": "instructor"})
    assert find_user("admin2").role == "instructor"
