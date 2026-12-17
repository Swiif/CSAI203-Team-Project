"""FR9 Access control (passcode): the rules for setting and checking a quiz passcode.

SRS FR9 / UC9: the instructor sets a passcode on a quiz; a blank passcode removes it.
Students are asked for it before the quiz starts, and a wrong code denies access.
Passcodes are stored hashed, like passwords (NFR2).
"""
from werkzeug.security import check_password_hash

from quizapp.models.database import hash_password, now_utc
from quizapp.models.entities.quiz_access import QuizAccessInfo
from quizapp.models.repositories.quiz_access_repository import QuizAccessRepository
from quizapp.models.services.errors import ForbiddenError, NotFoundError, ValidationError

MIN_PASSCODE_LENGTH = 4
MAX_PASSCODE_LENGTH = 32


class QuizAccessService:
    def __init__(self, repository: QuizAccessRepository | None = None, clock=now_utc):
        self.repository = repository or QuizAccessRepository()
        self.clock = clock

    # ---- instructor side -------------------------------------------------
    def get_quiz(self, quiz_id: int) -> QuizAccessInfo:
        quiz = self.repository.find_quiz(quiz_id)
        if quiz is None:
            raise NotFoundError("Quiz not found.")
        return quiz

    @staticmethod
    def can_manage(user: dict, quiz: QuizAccessInfo) -> bool:
        if user["role"] == "admin":
            return True
        return user["role"] == "instructor" and quiz.owner_id in (None, user["id"])

    def set_passcode(self, user: dict, quiz_id: int, passcode: str | None) -> str:
        """Save or remove the passcode. Returns "set" or "removed"."""
        quiz = self.get_quiz(quiz_id)
        if not self.can_manage(user, quiz):
            raise ForbiddenError("Only the quiz's instructor can change its passcode.")

        passcode = (passcode or "").strip()
        if not passcode:
            self.repository.delete_passcode(quiz.id)
            return "removed"
        if not MIN_PASSCODE_LENGTH <= len(passcode) <= MAX_PASSCODE_LENGTH:
            raise ValidationError(
                f"The passcode must be {MIN_PASSCODE_LENGTH}-{MAX_PASSCODE_LENGTH} characters long."
            )
        self.repository.save_passcode(quiz.id, hash_password(passcode), user["id"], self.clock().isoformat())
        return "set"

    # ---- student side ----------------------------------------------------
    def quiz_for_student(self, quiz_id: int) -> QuizAccessInfo:
        """Students can only reach published quizzes."""
        quiz = self.repository.find_quiz(quiz_id)
        if quiz is None or not quiz.is_published:
            raise NotFoundError("Quiz not found.")
        return quiz

    def requires_passcode(self, quiz_id: int) -> bool:
        return self.repository.find_passcode(quiz_id) is not None

    def passcode_version(self, quiz_id: int) -> str | None:
        record = self.repository.find_passcode(quiz_id)
        return record.updated_at if record else None

    def check_passcode(self, quiz_id: int, attempt: str | None) -> bool:
        record = self.repository.find_passcode(quiz_id)
        if record is None:
            return True
        attempt = (attempt or "").strip()
        return bool(attempt) and check_password_hash(record.passcode_hash, attempt)
