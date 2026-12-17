"""Access control shared by every Blueprint.

load_current_user() runs before each request and puts the signed-in user on
flask.g.user (a dict with id, username, role, full_name, email) or None.
A user is signed in by the web session cookie or, for the desktop/API client,
by an 'Authorization: Bearer <token>' header.

Use on routes:
    @login_required                    any signed-in user
    @role_required("instructor")       only these roles (admin is NOT added automatically)
"""
from functools import wraps

from flask import abort, g, jsonify, redirect, request, session, url_for

from quizapp.models.repositories.user_repository import UserRepository


def load_current_user() -> None:
    g.user = None
    users = UserRepository()
    token = _bearer_token()
    user = users.find_by_token(token) if token else None
    if user is None and session.get("user_id"):
        user = users.find_by_id(session["user_id"])
    if user is not None and not user.is_active:
        session.clear()
        user = None
    g.user = user.to_session_dict() if user else None


def is_api_request() -> bool:
    return request.path.startswith("/api/")


def safe_next_url(target: str | None) -> str | None:
    """Only follow ?next= links that stay on this site."""
    if target and target.startswith("/") and not target.startswith("//"):
        return target
    return None


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.get("user") is None:
            if is_api_request():
                return jsonify({"message": "You are not logged in. Please sign in first."}), 401
            return redirect(url_for("auth.login", next=request.full_path.rstrip("?")))
        return view(*args, **kwargs)

    return wrapped


def role_required(*roles):
    def decorator(view):
        @login_required
        @wraps(view)
        def wrapped(*args, **kwargs):
            if g.user["role"] not in roles:
                if is_api_request():
                    return jsonify({"message": "You do not have permission to do that."}), 403
                abort(403)
            return view(*args, **kwargs)

        return wrapped

    return decorator


# Older routes use this name; it means the same thing as login_required.
auth_required = login_required


def _bearer_token() -> str:
    header = request.headers.get("Authorization", "")
    return header.removeprefix("Bearer ").strip() if header.startswith("Bearer ") else ""
