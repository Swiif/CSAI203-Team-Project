import uuid
from werkzeug.security import check_password_hash, generate_password_hash
from quizapp.models.database import get_db


def get_user_by_token(token: str):
    row = get_db().execute(
        "SELECT id, username, role, token FROM users WHERE token = ?", (token,)
    ).fetchone()
    return dict(row) if row else None


def register_user(username: str, password: str, role: str):
    db = get_db()
    if db.execute("SELECT id FROM users WHERE username = ?", (username,)).fetchone():
        return None
    token = f"tok-{uuid.uuid4().hex[:16]}"
    db.execute(
        "INSERT INTO users (username, password_hash, role, token) VALUES (?, ?, ?, ?)",
        (username, generate_password_hash(password), role, token),
    )
    db.commit()
    return {"token": token, "user": {"username": username, "role": role}}


def authenticate_user(username: str, password: str):
    db = get_db()
    user = db.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
    if not user or not check_password_hash(user["password_hash"], password):
        return None
    token = user["token"] or f"tok-{uuid.uuid4().hex[:16]}"
    db.execute("UPDATE users SET token = ? WHERE id = ?", (token, user["id"]))
    db.commit()
    return {
        "token": token,
        "user": {"id": user["id"], "username": user["username"], "role": user["role"]},
    }