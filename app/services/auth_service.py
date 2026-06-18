from __future__ import annotations

from ..domain.enums import Role, UserStatus
from ..domain.errors import AuthError, ConflictError
from ..domain.models import User
from ..repositories.user_repository import UserRepository
from ..security.passwords import hash_password, verify_password
from . import require_text, validate_email, validate_password


class AuthService:
    """Registration, login and logout."""

    def __init__(self, users: UserRepository) -> None:
        self.users = users

    def register(self, name: str, surname: str, email: str, password: str) -> User:
        name = require_text(name, "First name", 80)
        surname = require_text(surname, "Surname", 80)
        email = validate_email(email)
        validate_password(password)
        if self.users.email_exists(email):
            raise ConflictError("An account with this e-mail already exists.")
        # Self-registration always creates a regular user; admins are promoted later.
        return self.users.create(
            name, surname, email, hash_password(password), Role.USER, UserStatus.OFFLINE
        )

    def login(self, email: str, password: str) -> User:
        email = validate_email(email)
        user = self.users.get_by_email(email)
        if user is None or not verify_password(password, user.password_hash):
            raise AuthError("Invalid e-mail or password.")
        self.users.update_status(user.id, UserStatus.ONLINE)
        user.status = UserStatus.ONLINE
        user.password_hash = None  # never keep the hash in memory past auth
        return user

    def logout(self, user_id: int) -> None:
        self.users.update_status(user_id, UserStatus.OFFLINE)
