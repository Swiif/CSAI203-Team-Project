"""User entity: one account row turned into a Python object with its own rules."""
from dataclasses import dataclass
from datetime import datetime
from typing import ClassVar

from quizapp.models.database import parse_iso


@dataclass
class User:
    ROLES: ClassVar[tuple] = ("admin", "instructor", "student")
    SELF_REGISTER_ROLES: ClassVar[tuple] = ("student", "instructor")

    id: int
    username: str
    password_hash: str
    role: str
    full_name: str = ""
    email: str | None = None
    token: str | None = None
    is_active: bool = True
    failed_login_attempts: int = 0
    locked_until: datetime | None = None
    created_at: str | None = None

    @classmethod
    def from_row(cls, row) -> "User":
        data = dict(row)
        return cls(
            id=data["id"],
            username=data["username"],
            password_hash=data["password_hash"],
            role=data["role"],
            full_name=data.get("full_name") or "",
            email=data.get("email"),
            token=data.get("token"),
            is_active=bool(data.get("is_active", 1)),
            failed_login_attempts=data.get("failed_login_attempts") or 0,
            locked_until=parse_iso(data.get("locked_until") or ""),
            created_at=data.get("created_at"),
        )

    @property
    def display_name(self) -> str:
        return self.full_name or self.username

    @property
    def is_admin(self) -> bool:
        return self.role == "admin"

    def is_locked(self, now: datetime) -> bool:
        """FR25: the account is locked while locked_until is in the future."""
        return self.locked_until is not None and now < self.locked_until

    def to_session_dict(self) -> dict:
        """The safe subset stored on flask.g for controllers and templates."""
        return {
            "id": self.id,
            "username": self.username,
            "role": self.role,
            "full_name": self.full_name,
            "email": self.email,
        }
