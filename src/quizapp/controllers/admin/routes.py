"""Admin Blueprint: FR21 user & role management (admins only)."""
from flask import flash, g, redirect, render_template, request, url_for

from quizapp.controllers.admin import bp
from quizapp.controllers.decorators import role_required
from quizapp.models.database import now_utc
from quizapp.models.entities.user import User
from quizapp.models.services.errors import ServiceError
from quizapp.models.services.user_admin_service import UserAdminService


@bp.get("/users")
@role_required("admin")
def users():
    search = request.args.get("q", "").strip()
    role = request.args.get("role", "").strip()
    return render_template(
        "admin/users.html",
        users=UserAdminService().list_users(search=search, role=role),
        search=search,
        role=role,
        roles=User.ROLES,
        now=now_utc(),
    )


@bp.post("/users/<int:user_id>/role")
@role_required("admin")
def change_role(user_id):
    return _run(lambda service: service.change_role(g.user["id"], user_id, request.form.get("role", "")),
                lambda user: f"{user.username} is now {user.role}.")


@bp.post("/users/<int:user_id>/active")
@role_required("admin")
def set_active(user_id):
    active = request.form.get("active") == "1"
    return _run(lambda service: service.set_active(g.user["id"], user_id, active),
                lambda user: f"{user.username} has been {'enabled' if user.is_active else 'disabled'}.")


@bp.post("/users/<int:user_id>/unlock")
@role_required("admin")
def unlock(user_id):
    return _run(lambda service: service.unlock(user_id), lambda user: f"{user.username} has been unlocked.")


def _run(action, success_message):
    """Run one admin action, flash the result, and go back to the filtered list."""
    try:
        user = action(UserAdminService())
    except ServiceError as exc:
        flash(str(exc), "error")
    else:
        flash(success_message(user), "success")
    return redirect(url_for("admin.users", q=request.form.get("q", ""), role=request.form.get("filter_role", "")))
