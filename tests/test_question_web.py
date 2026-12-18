from quizapp.models.database import get_db

PROMPT = "What does MVC stand for?"


def add_question(client, prompt=PROMPT, q_type="mcq", options="Model View Controller\nMain Visual Code",
                 answer="Model View Controller", points="2", tags=None):
    data = {"prompt": prompt, "q_type": q_type, "options": options,
            "correct_answer": answer, "points": points}
    if tags:
        data["tags"] = [str(t) for t in tags]
    return client.post("/questions/new", data=data)


def question_id(app, prompt):
    with app.app_context():
        row = get_db().execute("SELECT id FROM questions WHERE prompt = ?", (prompt,)).fetchone()
        return row["id"] if row else None


def tag_id(app, name):
    with app.app_context():
        row = get_db().execute("SELECT id FROM tags WHERE name = ?", (name,)).fetchone()
        return row["id"] if row else None


# ---- FR2: create a question ---------------------------------------------------
def test_instructor_can_create_mcq_question(client, login):
    login("instructor")
    resp = add_question(client)
    assert resp.status_code == 302
    page = client.get("/questions")
    assert PROMPT.encode() in page.data


def test_answer_must_be_one_of_the_options(app, client, login):
    login("instructor")
    resp = add_question(client, answer="Something else")
    assert resp.status_code == 200
    assert b"must be one of the options" in resp.data
    assert question_id(app, PROMPT) is None


def test_bad_points_are_refused_with_a_message(client, login):
    login("instructor")
    assert b"whole number" in add_question(client, points="abc").data
    assert b"greater than 0" in add_question(client, points="0").data


def test_empty_prompt_and_too_few_options_are_refused(client, login):
    login("instructor")
    assert b"cannot be empty" in add_question(client, prompt="").data
    assert b"at least 2 options" in add_question(client, options="Only one").data


def test_duplicate_question_is_refused(client, login):
    login("instructor")
    add_question(client)
    resp = add_question(client)
    assert resp.status_code == 200
    assert b"already exists" in resp.data


def test_student_gets_403_on_question_pages(client, login):
    login("student")
    assert client.get("/questions").status_code == 403
    assert client.get("/questions/new").status_code == 403
    assert add_question(client).status_code == 403


# ---- FR3: question bank (search, filter, edit, delete) --------------------------
def test_search_by_keyword_ignores_case(client, login):
    login("instructor")
    add_question(client)
    add_question(client, prompt="Name a Python keyword", options="def\nfoo", answer="def")
    page = client.get("/questions?q=mvc")
    assert PROMPT.encode() in page.data
    assert b"Name a Python keyword" not in page.data


def test_filter_by_type(client, login):
    login("instructor")
    add_question(client)
    add_question(client, prompt="Flask has Blueprints.", q_type="true_false", options="", answer="True")
    page = client.get("/questions?type=true_false")
    assert b"Flask has Blueprints." in page.data
    assert PROMPT.encode() not in page.data


def test_edit_question_changes_the_text(app, client, login):
    login("instructor")
    add_question(client)
    qid = question_id(app, PROMPT)
    resp = client.post(f"/questions/{qid}/edit", data={
        "prompt": "Edited question text", "q_type": "mcq",
        "options": "Model View Controller\nMain Visual Code",
        "correct_answer": "Model View Controller", "points": "3",
    })
    assert resp.status_code == 302
    page = client.get("/questions")
    assert b"Edited question text" in page.data
    assert PROMPT.encode() not in page.data


def test_delete_question(app, client, login):
    login("instructor")
    add_question(client)
    qid = question_id(app, PROMPT)
    resp = client.post(f"/questions/{qid}/delete", follow_redirects=True)
    assert b"Question deleted" in resp.data
    assert question_id(app, PROMPT) is None


def test_delete_refused_when_question_is_used_in_a_quiz(app, client, login):
    login("instructor")
    add_question(client)
    qid = question_id(app, PROMPT)
    with app.app_context():
        db = get_db()
        cur = db.execute("INSERT INTO quizzes (title) VALUES (?)", ("Quiz 1",))
        db.execute("INSERT INTO quiz_questions (quiz_id, question_id, points) VALUES (?, ?, ?)",
                   (cur.lastrowid, qid, 2))
        db.commit()
    resp = client.post(f"/questions/{qid}/delete", follow_redirects=True)
    assert b"cannot be deleted" in resp.data
    assert question_id(app, PROMPT) == qid


# ---- FR4: tags --------------------------------------------------------------------
def test_instructor_can_create_a_tag(client, login):
    login("instructor")
    resp = client.post("/questions/tags", data={"name": "Architecture"}, follow_redirects=True)
    assert b"Tag created" in resp.data
    assert b"Architecture" in client.get("/questions").data


def test_empty_and_duplicate_tags_are_refused(client, login):
    login("instructor")
    assert b"Tag name is required" in client.post("/questions/tags", data={"name": " "}, follow_redirects=True).data
    client.post("/questions/tags", data={"name": "Architecture"})
    resp = client.post("/questions/tags", data={"name": "Architecture"}, follow_redirects=True)
    assert b"already exists" in resp.data


def test_attach_tag_and_filter_the_bank_by_it(app, client, login):
    login("instructor")
    client.post("/questions/tags", data={"name": "Architecture"})
    tid = tag_id(app, "Architecture")
    add_question(client, tags=[tid])
    add_question(client, prompt="An untagged question", options="a\nb", answer="a")
    page = client.get(f"/questions?tag={tid}")
    assert PROMPT.encode() in page.data
    assert b"An untagged question" not in page.data


def test_students_cannot_create_tags(client, login):
    login("student")
    assert client.post("/questions/tags", data={"name": "Hack"}).status_code == 403
    

# ---- old bugs that must stay fixed ----------------------------------------------
def test_unknown_question_type_is_refused(app, client, login):
    login("instructor")
    resp = add_question(client, prompt="Write an essay", q_type="essay", options="", answer="Anything")
    assert resp.status_code == 200
    assert question_id(app, "Write an essay") is None


def test_create_saves_options_and_date(app, client, login):
    login("instructor")
    assert add_question(client).status_code == 302
    with app.app_context():
        row = get_db().execute(
            "SELECT options_json, created_at FROM questions WHERE prompt = ?", (PROMPT,)
        ).fetchone()
    assert "Model View Controller" in row["options_json"]
    assert row["created_at"]