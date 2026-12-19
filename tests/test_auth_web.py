"""FR1 login UI and NFR2 access control, end to end through app.test_client()."""
import pytest


def test_login_page_renders_with_demo_hint(client):
    response = client.get("/login")
    assert response.status_code == 200
    assert b"Sign in" in response.data
    assert b"Demo accounts" in response.data


def test_home_sends_visitors_to_login(client):
    response = client.get("/")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")


@pytest.mark.parametrize("username, landing", [("student", "/dashboard"), ("instructor", "/dashboard"), ("admin", "/admin/users")])
def test_valid_login_redirects_by_role(login, username, landing):
    response = login(username)
    assert response.status_code == 302
    assert response.headers["Location"] == landing


def test_dashboard_greets_the_user_and_shows_the_role(login, client):
    login("student")
    page = client.get("/dashboard").get_data(as_text=True)
    assert "Hello, Demo Student" in page
    assert "Student" in page
    assert "Manage users" not in page


def test_admin_dashboard_has_user_management_card(login, client):
    login("admin")
    assert "Manage users" in client.get("/dashboard").get_data(as_text=True)


def test_invalid_login_shows_inline_error_and_stays_signed_out(login, client):
    response = login("student", "wrong-password")
    assert response.status_code == 200
    assert "Invalid username/email or password." in response.get_data(as_text=True)
    assert client.get("/dashboard").status_code == 302


@pytest.mark.parametrize("path", ["/dashboard", "/profile", "/admin/users"])
def test_protected_pages_redirect_to_login(client, path):
    """NFR2: every protected page sends a signed-out visitor to /login."""
    response = client.get(path)
    assert response.status_code == 302
    assert "/login?next=" in response.headers["Location"]


def test_login_returns_to_the_page_that_was_asked_for(client):
    response = client.post("/login?next=/profile", data={"identifier": "student", "password": "pass123"})
    assert response.headers["Location"] == "/profile"


@pytest.mark.parametrize("target", ["//evil.example", "https://evil.example/x"])
def test_login_ignores_next_links_to_other_sites(client, target):
    response = client.post(f"/login?next={target}", data={"identifier": "student", "password": "pass123"})
    assert response.headers["Location"] == "/dashboard"


def test_signed_in_user_skips_the_login_and_register_pages(login, client):
    login("student")
    assert client.get("/login").headers["Location"] == "/dashboard"
    assert client.get("/register").headers["Location"] == "/dashboard"
    assert client.get("/").headers["Location"] == "/dashboard"


def test_logout_ends_the_session(login, client):
    login("student")
    response = client.post("/logout", follow_redirects=True)
    assert "You have been signed out." in response.get_data(as_text=True)
    assert client.get("/dashboard").status_code == 302


def test_register_creates_the_account_and_signs_in(client, login):
    response = client.post(
        "/register",
        data={
            "full_name": "Rana Hany",
            "username": "rana",
            "email": "rana@uni.edu",
            "role": "instructor",
            "password": "secret1",
            "confirm_password": "secret1",
        },
        follow_redirects=True,
    )
    page = response.get_data(as_text=True)
    assert "Your account is ready." in page
    assert "Hello, Rana Hany" in page

    client.post("/logout")
    assert login("rana@uni.edu", "secret1").headers["Location"] == "/dashboard"


def test_register_page_renders(client):
    assert b"Create an account" in client.get("/register").data


@pytest.mark.parametrize(
    "overrides, message",
    [
        ({"confirm_password": "different"}, "The passwords do not match."),
        ({"username": "student"}, "That username is already taken."),
        ({"password": "123", "confirm_password": "123"}, "at least 6 characters"),
    ],
)
def test_register_shows_errors(client, overrides, message):
    data = {"full_name": "X", "username": "fresh", "email": "", "role": "student", "password": "secret1", "confirm_password": "secret1"}
    data.update(overrides)
    response = client.post("/register", data=data)
    assert response.status_code == 200
    assert message in response.get_data(as_text=True)


def test_unknown_page_uses_the_404_template(client):
    response = client.get("/no-such-page")
    assert response.status_code == 404
    assert b"Page not found" in response.data


def test_student_gets_a_gradebook_link_in_the_menu_and_on_the_dashboard(login, client):
    login("student")
    assert 'href="/gradebook"' in client.get("/profile").get_data(as_text=True)  # menu only
    assert client.get("/dashboard").get_data(as_text=True).count('href="/gradebook"') == 2  # menu + card


@pytest.mark.parametrize("username", ["instructor", "admin"])
def test_staff_do_not_get_the_gradebook_link(login, client, username):
    login(username)
    assert "/gradebook" not in client.get("/dashboard").get_data(as_text=True)
