from flask import g, jsonify, request

from quizapp.controllers.auth import bp
from quizapp.controllers.decorators import auth_required
from quizapp.models.user_model import authenticate_user, register_user


@bp.get("/api/health")
def health():
    return jsonify({"status": "ok"})


@bp.post("/api/auth/register")
def register():
    data = request.get_json(silent=True) or {}
    username = (data.get("username") or data.get("email") or data.get("name") or "").strip()
    password = data.get("password") or ""
    role = data.get("role") if data.get("role") in ("student", "instructor") else "student"
    if not username or not password:
        return jsonify({"message": "Email/username and password are required."}), 400
    created = register_user(username, password, role)
    if not created:
        return jsonify({"message": "That account already exists."}), 409
    return jsonify({"message": "Registered", **created}), 201


@bp.post("/api/auth/login")
def login():
    data = request.get_json(silent=True) or {}
    username = (data.get("username") or data.get("email") or "").strip()
    password = data.get("password") or ""
    result = authenticate_user(username, password)
    if not result:
        return jsonify({"message": "Invalid email/username or password."}), 401
    return jsonify(result)


@bp.get("/api/auth/me")
@auth_required
def me():
    return jsonify({"user": {"id": g.user["id"], "username": g.user["username"], "role": g.user["role"]}})