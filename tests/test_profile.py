"""FR5 profile and password change, end to end."""


def change_password(client, current, new, confirm=None):
    return client.post(
        "/profile",
        data={"current_password": current, "new_password": new, "confirm_password": confirm or new},
        follow_redirects=True,
    )


def test_profile_shows_account_details(login, client):
    login("student")
    page = client.get("/profile").get_data(as_text=True)
    for text in ("Demo Student", "student@quizapp.local", "Change password"):
        assert text in page


def test_changing_the_password_replaces_the_old_one(login, client):
    login("student")
    response = change_password(client, "pass123", "brandnew1")
    assert "Your password has been changed." in response.get_data(as_text=True)

    client.post("/logout")
    assert login("student", "pass123").status_code == 200  # old password now fails
    assert login("student", "brandnew1").headers["Location"] == "/dashboard"


def test_wrong_current_password_is_rejected(login, client):
    login("student")
    response = change_password(client, "not-my-password", "brandnew1")
    assert "Your current password is incorrect." in response.get_data(as_text=True)


def test_new_passwords_must_match(login, client):
    login("student")
    response = change_password(client, "pass123", "brandnew1", "brandnew2")
    assert "The new passwords do not match." in response.get_data(as_text=True)
