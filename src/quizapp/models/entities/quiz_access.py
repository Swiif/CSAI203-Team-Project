"""FR9 entities: what the passcode feature needs to know about a quiz."""
from dataclasses import dataclass


@dataclass(frozen=True)
class QuizAccessInfo:
    """Read-only view of a quiz for access checks (the quiz itself belongs to the quizzes module)."""

    id: int
    title: str
    is_published: bool
    owner_id: int | None = None


@dataclass(frozen=True)
class QuizPasscode:
    quiz_id: int
    passcode_hash: str
    updated_at: str  # changes every time the passcode changes; used to expire old session grants
