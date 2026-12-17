"""Auth Blueprint: web pages (login, register, dashboard, profile) and the JSON API.

Controllers only read the request, call a service, and pick a template or a
JSON response. All rules live in AuthService; all SQL lives in UserRepository.
"""
from flask import flash, g, jsonify, redirect, render_template, request, session, url_for

from quizapp.controllers.auth import bp
from quizapp.controllers.decorators import load_current_user, login_required
from quizapp.models.services.auth_service import AuthService, LoginResult
from quizapp.models.services.errors import ServiceError

bp.before_app_request(load_current_user)


# ---- web pages -------------------------------------------------------------
@bp.get("/")
def index():
    return redirect(url_for("auth.dashboard" if g.user else "auth.login"))


@bp.route("/login", methods=["GET", "POST"])
def login():
    """FR1 login page, FR25 lockout messages."""
    if g.user:
        return redirect(url_for("auth.dashboard"))

    error = None
    identifier = ""
    if request.method == "POST":
        identifier = request.form.get("identifier", "").strip()
        result = AuthService().login(identifier, request.form.get("password", ""))
        if result.ok:
            session.clear()
            session["user_id"] = result.user.id
            flash(f"Welcome back, {result.user.display_name}!", "success")
            return redirect(_safe_next(request.args.get("next")) or _home_for(result.user.role))
        error = _login_error_message(result)

    return render_template("auth/login.html", error=error, identifier=identifier)


@bp.route("/register", methods=["GET", "POST"])
def register():
    if g.user:
        return redirect(url_for("auth.dashboard"))

    form = request.form
    if request.method == "POST":
        if form.get("password", "") != form.get("confirm_password", ""):
            flash("The passwords do not match.", "error")
            return render_template("auth/register.html", form=form)
        try:
            user = AuthService().register(
                username=form.get("username", ""),
                password=form.get("password", ""),
                role=form.get("role", "student"),
                full_name=form.get("full_name", ""),
                email=form.get("email", ""),
            )
        except ServiceError as exc:
            flash(str(exc), "error")
            return render_template("auth/register.html", form=form)
        session.clear()
        session["user_id"] = user.id
        flash("Your account is ready.", "success")
        return redirect(url_for("auth.dashboard"))

    return render_template("auth/register.html", form=form)


@bp.post("/logout")
def logout():
    session.clear()
    flash("You have been signed out.", "info")
    return redirect(url_for("auth.login"))


@bp.get("/dashboard")
@login_required
def dashboard():
    return render_template("auth/dashboard.html")


@bp.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    """FR5: view the account and change the password."""
    if request.method == "POST":
        try:
            AuthService().change_password(
                g.user["id"],
                request.form.get("current_password", ""),
                request.form.get("new_password", ""),
                request.form.get("confirm_password", ""),
            )
        except ServiceError as exc:
            flash(str(exc), "error")
        else:
            flash("Your password has been changed.", "success")
            return redirect(url_for("auth.profile"))
    return render_template("auth/profile.html")


# ---- JSON API (used by the desktop client) ----------------------------------
@bp.get("/api/health")
def health():
    return jsonify({"status": "ok"})


@bp.post("/api/auth/register")
def api_register():
    data = request.get_json(silent=True) or {}
    service = AuthService()
    try:
        user = service.register(
            username=data.get("username") or "",
            password=data.get("password") or "",
            role=data.get("role") or "student",
            full_name=data.get("full_name") or data.get("name") or "",
            email=data.get("email") or "",
        )
    except ServiceError as exc:
        return jsonify({"message": str(exc)}), exc.status_code
    token = service.issue_token(user)
    return jsonify({"message": "Registered", "token": token, "user": _public_user(user)}), 201


@bp.post("/api/auth/login")
def api_login():
    data = request.get_json(silent=True) or {}
    service = AuthService()
    result = service.login(data.get("username") or data.get("email") or "", data.get("password") or "")
    if not result.ok:
        status = {"locked": 423, "disabled": 403}.get(result.status, 401)
        return jsonify({"message": _login_error_message(result)}), status
    return jsonify({"token": service.issue_token(result.user), "user": _public_user(result.user)})


@bp.get("/api/auth/me")
@login_required
def api_me():
    return jsonify({"user": {key: g.user[key] for key in ("id", "username", "role", "full_name", "email")}})


# ---- helpers ------------------------------------------------------------------
def _login_error_message(result: LoginResult) -> str:
    if result.status == "locked":
        until = result.locked_until.strftime("%H:%M UTC") if result.locked_until else "later"
        return f"Too many failed attempts. This account is locked until {until}."
    if result.status == "disabled":
        return "This account has been disabled. Please contact an administrator."
    message = "Invalid username/email or password."
    if result.attempts_left is not None and result.attempts_left <= 2:
        plural = "attempt" if result.attempts_left == 1 else "attempts"
        message += f" {result.attempts_left} {plural} left before the account is locked."
    return message


def _home_for(role: str) -> str:
    return url_for("admin.users") if role == "admin" else url_for("auth.dashboard")


def _safe_next(target: str | None) -> str | None:
    """Only follow ?next= links that stay on this site."""
    if target and target.startswith("/") and not target.startswith("//"):
        return target
    return None


def _public_user(user) -> dict:
    return {"id": user.id, "username": user.username, "role": user.role, "full_name": user.full_name, "email": user.email}
