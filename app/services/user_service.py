from __future__ import annotations

from ..domain.enums import Role, UserStatus
from ..domain.errors import NotFoundError, PermissionDenied, ValidationError
from ..domain.models import User
from ..repositories.user_repository import UserRepository
from ..security.passwords import hash_password, verify_password
from . import require_text, validate_email, validate_password


class UserService:
    """Self-service profile actions plus the admin "personnel management" module."""

    def __init__(self, users: UserRepository) -> None:
        self.users = users

    # ---- guards -------------------------------------------------------------
    @staticmethod
    def _require_admin(actor: User) -> None:
        if not actor.is_admin:
            raise PermissionDenied("Only an Administrator may manage accounts.")

    def _get_or_404(self, user_id: int) -> User:
        user = self.users.get_by_id(user_id)
        if user is None:
            raise NotFoundError("User not found.")
        return user

    # ---- admin: personnel management ---------------------------------------
    def list_users(self, actor: User) -> list[User]:
        self._require_admin(actor)
        return self.users.list_all()

    def create_user(
        self, actor: User, name: str, surname: str, email: str, password: str, role: Role
    ) -> User:
        self._require_admin(actor)
        name = require_text(name, "First name", 80)
        surname = require_text(surname, "Surname", 80)
        email = validate_email(email)
        validate_password(password)
        if self.users.email_exists(email):
            raise ValidationError("An account with this e-mail already exists.")
        return self.users.create(name, surname, email, hash_password(password), role)

    def update_user(
        self, actor: User, user_id: int, name: str, surname: str, email: str, role: Role
    ) -> User:
        self._require_admin(actor)
        target = self._get_or_404(user_id)
        name = require_text(name, "First name", 80)
        surname = require_text(surname, "Surname", 80)
        email = validate_email(email)
        if self.users.email_exists(email, exclude_id=user_id):
            raise ValidationError("Another account already uses this e-mail.")
        # Never let the last administrator be demoted — it would lock everyone out.
        if target.is_admin and role != Role.ADMIN and self.users.count_admins() <= 1:
            raise ValidationError("Cannot demote the last Administrator.")
        self.users.update_profile(user_id, name, surname)
        self.users.update_email(user_id, email)
        self.users.update_role(user_id, role)
        return self._get_or_404(user_id)

    def delete_user(self, actor: User, user_id: int) -> None:
        self._require_admin(actor)
        if user_id == actor.id:
            raise ValidationError("You cannot delete your own account while signed in.")
        target = self._get_or_404(user_id)
        if target.is_admin and self.users.count_admins() <= 1:
            raise ValidationError("Cannot delete the last Administrator.")
        self.users.delete(user_id)

    def reset_password(self, actor: User, user_id: int, new_password: str) -> None:
        self._require_admin(actor)
        self._get_or_404(user_id)
        validate_password(new_password)
        self.users.update_password(user_id, hash_password(new_password))

    # ---- self-service -------------------------------------------------------
    def update_own_profile(self, actor: User, name: str, surname: str) -> User:
        name = require_text(name, "First name", 80)
        surname = require_text(surname, "Surname", 80)
        return self.users.update_profile(actor.id, name, surname)

    def set_status(self, actor: User, status: UserStatus) -> None:
        self.users.update_status(actor.id, status)

    def change_own_password(self, actor: User, old_password: str, new_password: str) -> None:
        stored = self.users.get_by_email(actor.email)
        if stored is None or not verify_password(old_password, stored.password_hash):
            raise ValidationError("Current password is incorrect.")
        validate_password(new_password)
        self.users.update_password(actor.id, hash_password(new_password))

    def search(self, query: str, exclude_id: int | None = None) -> list[User]:
        query = (query or "").strip()
        if not query:
            return []
        return self.users.search(query, exclude_id=exclude_id)
