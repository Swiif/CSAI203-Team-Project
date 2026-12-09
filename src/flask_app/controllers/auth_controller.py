import os
import hmac
import hashlib
import base64
import json
import time
from flask import request, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
from src.flask_app.models.user_model import create_user, find_user_by_email, find_user_by_id

SECRET_KEY = os.environ.get("JWT_SECRET", "fallback_secret")

def _b64url_encode(data_bytes):
    return base64.urlsafe_b64encode(data_bytes).rstrip(b"=").decode("utf-8")

def _b64url_decode(data_str):
    padding = "=" * (-len(data_str) % 4)
    return base64.urlsafe_b64decode((data_str + padding).encode("utf-8"))

def generate_token(user_id, role):
    header = _b64url_encode(json.dumps({"alg": "HS256", "typ": "JWT"}).encode("utf-8"))
    payload_obj = {
        "user_id": user_id,
        "role": role,
        "exp": int(time.time()) + 7 * 24 * 3600,
    }
    payload = _b64url_encode(json.dumps(payload_obj).encode("utf-8"))
    signing_input = f"{header}.{payload}".encode("utf-8")
    sig = hmac.new(SECRET_KEY.encode("utf-8"), signing_input, hashlib.sha256).digest()
    return f"{header}.{payload}.{_b64url_encode(sig)}"

def verify_token(token):
    try:
        parts = token.split(".")
        if len(parts) != 3:
            return None
        header, payload, signature = parts
        signing_input = f"{header}.{payload}".encode("utf-8")
        expected_sig = hmac.new(SECRET_KEY.encode("utf-8"), signing_input, hashlib.sha256).digest()
        actual_sig = _b64url_decode(signature)
        if not hmac.compare_digest(expected_sig, actual_sig):
            return None
        payload_data = json.loads(_b64url_decode(payload).decode("utf-8"))
        if payload_data.get("exp", 0) < int(time.time()):
            return None
        return payload_data
    except Exception:
        return None

def register():
    data = request.get_json(silent=True) or {}
    full_name = data.get("full_name")
    email = data.get("email")
    password = data.get("password")
    role = data.get("role")
    if not full_name or not email or not password or not role:
        return jsonify({"message": "All fields are required"}), 400
    if find_user_by_email(email):
        return jsonify({"message": "Email already registered"}), 409
    password_hash = generate_password_hash(password)
    user = create_user(full_name, email, password_hash, role)
    token = generate_token(user["user_id"], user["role"])
    return jsonify({
        "token": token,
        "user": {
            "user_id": user["user_id"],
            "full_name": user["full_name"],
            "email": user["email"],
            "role": user["role"],
        },
    }), 201

def login():
    data = request.get_json(silent=True) or {}
    email = data.get("email")
    password = data.get("password")
    if not email or not password:
        return jsonify({"message": "Email and password are required"}), 400
    user = find_user_by_email(email)
    if not user or not check_password_hash(user["password_hash"], password):
        return jsonify({"message": "Invalid credentials"}), 401
    token = generate_token(user["user_id"], user["role"])
    return jsonify({
        "token": token,
        "user": {
            "user_id": user["user_id"],
            "full_name": user["full_name"],
            "email": user["email"],
            "role": user["role"],
        },
    }), 200

def get_me():
    auth_header = request.headers.get("Authorization", "")
    if not auth_header.startswith("Bearer "):
        return jsonify({"message": "Unauthorized"}), 401
    token = auth_header.split(" ", 1)[1].strip()
    claims = verify_token(token)
    if not claims:
        return jsonify({"message": "Invalid or expired token"}), 401
    user = find_user_by_id(claims.get("user_id"))
    if not user:
        return jsonify({"message": "User not found"}), 404
    return jsonify({
        "user": {
            "user_id": user["user_id"],
            "full_name": user["full_name"],
            "email": user["email"],
            "role": user["role"],
        }
    }), 200
