"""FR21 Admin user & role management: the rules an admin must follow."""
from quizapp.models.entities.user import User
from quizapp.models.repositories.user_repository import UserRepository
from quizapp.models.services.errors import NotFoundError, ValidationError


class UserAdminService:
    def __init__(self, users: UserRepository | None = None):
        self.users = users or UserRepository()

    def list_users(self, search: str = "", role: str = "") -> list[User]:
        if role and role not in User.ROLES:
            role = ""
        return self.users.list_users(search=search, role=role)

    def change_role(self, admin_id: int, user_id: int, new_role: str) -> User:
        user = self._get(user_id)
        if new_role not in User.ROLES:
            raise ValidationError("Unknown role.")
        if user.id == admin_id:
            raise ValidationError("You cannot change your own role.")
        if user.is_admin and new_role != "admin" and self._is_last_active_admin(user):
            raise ValidationError("At least one active admin must remain.")
        self.users.update_role(user.id, new_role)
        return self._get(user.id)

    def set_active(self, admin_id: int, user_id: int, active: bool) -> User:
        user = self._get(user_id)
        if user.id == admin_id and not active:
            raise ValidationError("You cannot disable your own account.")
        if not active and user.is_admin and self._is_last_active_admin(user):
            raise ValidationError("At least one active admin must remain.")
        self.users.set_active(user.id, active)
        if not active:
            self.users.set_token(user.id, None)  # ends any desktop/API session
        return self._get(user.id)

    def unlock(self, user_id: int) -> User:
        """FR21 + FR25: an admin can end a lockout early."""
        user = self._get(user_id)
        self.users.clear_login_failures(user.id)
        return self._get(user.id)

    def _get(self, user_id: int) -> User:
        user = self.users.find_by_id(user_id)
        if user is None:
            raise NotFoundError("User not found.")
        return user

    def _is_last_active_admin(self, user: User) -> bool:
        return user.is_active and self.users.count_active_admins() <= 1
