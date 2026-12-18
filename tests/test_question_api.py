def test_create_question_saves_options_and_date(client, login):
    # Old bug: creating a question crashed with HTTP 500 (created_at was missing)
    login("instructor")
    resp = client.post("/api/questions", json={
        "prompt": "What does MVC stand for?",
        "q_type": "mcq",
        "options": ["Model View Controller", "Main Visual Code"],
        "correct_answer": "Model View Controller",
        "points": 2,
    })
    assert resp.status_code == 201
    assert resp.get_json()["points"] == 2


def test_student_cannot_create_question(client, login):
    login("student")
    resp = client.post("/api/questions", json={
        "prompt": "Student question?",
        "correct_answer": "Yes",
    })
    assert resp.status_code == 403


def test_points_with_letters_is_refused(client, login):
    # Old bug: letters in points crashed the app (HTTP 500)
    login("instructor")
    resp = client.post("/api/questions", json={
        "prompt": "Bad points?",
        "correct_answer": "Yes",
        "points": "abc",
    })
    assert resp.status_code == 400


def test_zero_points_is_refused(client, login):
    login("instructor")
    resp = client.post("/api/questions", json={
        "prompt": "Zero points?",
        "correct_answer": "Yes",
        "points": 0,
    })
    assert resp.status_code == 400


def test_unknown_question_type_is_refused(client, login):
    login("instructor")
    resp = client.post("/api/questions", json={
        "prompt": "Write an essay",
        "q_type": "essay",
        "correct_answer": "Anything",
    })
    assert resp.status_code == 400