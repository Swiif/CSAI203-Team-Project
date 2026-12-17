"""Access-control decorators shared by every Blueprint."""
from functools import wraps

from flask import g, jsonify, request

from quizapp.models.user_model import get_user_by_token


def auth_required(fn):
    """Allow the request only with a valid 'Authorization: Bearer <token>' header."""

    @wraps(fn)
    def wrapper(*args, **kwargs):
        auth_header = request.headers.get("Authorization", "")
        token = auth_header.removeprefix("Bearer ").strip() if auth_header.startswith("Bearer ") else ""
        if not token:
            return jsonify({"message": "You are not logged in. Please sign in first."}), 401
        user = get_user_by_token(token)
        if not user:
            return jsonify({"message": "Your session expired. Please sign in again."}), 401
        g.user = user
        return fn(*args, **kwargs)

    return wrapper
