"""Authentication rules: register, login with lockout (FR25), tokens, password change (FR5)."""
import re
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Callable

from flask import current_app
from werkzeug.security import check_password_hash

from quizapp.models.database import hash_password, now_utc
from quizapp.models.entities.user import User
from quizapp.models.repositories.user_repository import UserRepository
from quizapp.models.services.errors import ConflictError, ValidationError

USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9._-]{3,30}$")
MIN_PASSWORD_LENGTH = 6


@dataclass
class LoginResult:
    """Outcome of one login attempt. status is ok, invalid, locked or disabled."""

    status: str
    user: User | None = None
    locked_until: datetime | None = None
    attempts_left: int | None = None

    @property
    def ok(self) -> bool:
        return self.status == "ok"


class AuthService:
    def __init__(
        self,
        users: UserRepository | None = None,
        max_failed_logins: int | None = None,
        lockout_minutes: int | None = None,
        clock: Callable[[], datetime] = now_utc,
    ):
        self.users = users or UserRepository()
        self.max_failed_logins = max_failed_logins or current_app.config["MAX_FAILED_LOGINS"]
        self.lockout_minutes = lockout_minutes or current_app.config["LOCKOUT_MINUTES"]
        self.clock = clock

    # ---- registration ------------------------------------------------------
    def register(self, username: str, password: str, role: str, full_name: str = "", email: str | None = None) -> User:
        username = (username or "").strip()
        full_name = (full_name or "").strip()
        email = (email or "").strip().lower() or None

        if not USERNAME_PATTERN.match(username):
            raise ValidationError("Username must be 3-30 characters: letters, numbers, dot, dash or underscore.")
        if email and "@" not in email:
            raise ValidationError("Enter a valid email address.")
        if role not in User.SELF_REGISTER_ROLES:
            raise ValidationError("Choose Student or Instructor.")
        self._check_password_strength(password)
        if self.users.username_taken(username):
            raise ConflictError("That username is already taken.")
        if email and self.users.email_taken(email):
            raise ConflictError("That email is already registered.")

        return self.users.create(username, hash_password(password), role, full_name, email)

    # ---- login (FR1 + FR25) ------------------------------------------------
    def login(self, identifier: str, password: str) -> LoginResult:
        user = self.users.find_by_login(identifier or "")
        if user is None:
            return LoginResult("invalid")

        now = self.clock()
        if user.is_locked(now):
            return LoginResult("locked", user=user, locked_until=user.locked_until)

        if not check_password_hash(user.password_hash, password or ""):
            return self._register_failure(user, now)

        if not user.is_active:
            return LoginResult("disabled", user=user)

        if user.failed_login_attempts or user.locked_until:
            self.users.clear_login_failures(user.id)
        return LoginResult("ok", user=self.users.find_by_id(user.id))

    def _register_failure(self, user: User, now: datetime) -> LoginResult:
        attempts = user.failed_login_attempts + 1
        if attempts >= self.max_failed_logins:
            locked_until = now + timedelta(minutes=self.lockout_minutes)
            # The counter restarts so the user gets a fresh set of tries once the lock ends.
            self.users.record_failed_login(user.id, 0, locked_until)
            return LoginResult("locked", user=user, locked_until=locked_until)
        self.users.record_failed_login(user.id, attempts, None)
        return LoginResult("invalid", user=user, attempts_left=self.max_failed_logins - attempts)

    # ---- API tokens ----------------------------------------------------------
    def issue_token(self, user: User) -> str:
        token = user.token or f"tok-{uuid.uuid4().hex}"
        if token != user.token:
            self.users.set_token(user.id, token)
        return token

    def user_for_token(self, token: str) -> User | None:
        return self.users.find_by_token(token) if token else None

    # ---- profile (FR5) -------------------------------------------------------
    def change_password(self, user_id: int, current_password: str, new_password: str, confirm_password: str) -> None:
        user = self.users.find_by_id(user_id)
        if user is None or not check_password_hash(user.password_hash, current_password or ""):
            raise ValidationError("Your current password is incorrect.")
        if new_password != confirm_password:
            raise ValidationError("The new passwords do not match.")
        if new_password == current_password:
            raise ValidationError("Choose a password different from your current one.")
        self._check_password_strength(new_password)
        self.users.update_password(user.id, hash_password(new_password))

    @staticmethod
    def _check_password_strength(password: str) -> None:
        if len(password or "") < MIN_PASSWORD_LENGTH:
            raise ValidationError(f"Password must be at least {MIN_PASSWORD_LENGTH} characters.")
