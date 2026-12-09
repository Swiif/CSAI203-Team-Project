from functools import wraps
from flask import Blueprint, g, jsonify, request
from models.user_model import authenticate_user, get_user_by_token, register_user

auth_bp = Blueprint("auth", __name__)


def auth_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        auth_header = request.headers.get("Authorization", "")
        token = auth_header.replace("Bearer ", "").strip() if auth_header.startswith("Bearer ") else ""
        if not token:
            return jsonify({"message": "You are not logged in. Please sign in first."}), 401
        user = get_user_by_token(token)
        if not user:
            return jsonify({"message": "Your session expired. Please sign in again."}), 401
        g.user = user
        return fn(*args, **kwargs)

    return wrapper


@auth_bp.get("/api/health")
def health():
    return jsonify({"status": "ok"})


@auth_bp.post("/api/auth/register")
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


@auth_bp.post("/api/auth/login")
def login():
    data = request.get_json(silent=True) or {}
    username = (data.get("username") or data.get("email") or "").strip()
    password = data.get("password") or ""
    result = authenticate_user(username, password)
    if not result:
        return jsonify({"message": "Invalid email/username or password."}), 401
    return jsonify(result)


@auth_bp.get("/api/auth/me")
@auth_required
def me():
    return jsonify({"user": {"id": g.user["id"], "username": g.user["username"], "role": g.user["role"]}})