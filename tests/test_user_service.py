from unittest.mock import MagicMock

import pytest

from app.domain.enums import Role
from app.domain.errors import PermissionDenied, ValidationError
from app.services.user_service import UserService
from tests.factories import make_user


def test_list_users_requires_admin(user):
    with pytest.raises(PermissionDenied):
        UserService(MagicMock()).list_users(user)


def test_admin_can_create_user(admin):
    repo = MagicMock()
    repo.email_exists.return_value = False
    repo.create.return_value = make_user()
    UserService(repo).create_user(admin, "A", "B", "a@example.com", "secret1", Role.USER)
    repo.create.assert_called_once()


def test_regular_user_cannot_create_user(user):
    with pytest.raises(PermissionDenied):
        UserService(MagicMock()).create_user(user, "A", "B", "a@example.com", "secret1", Role.USER)


def test_cannot_demote_last_admin(admin):
    repo = MagicMock()
    repo.get_by_id.return_value = make_user(5, Role.ADMIN)
    repo.email_exists.return_value = False
    repo.count_admins.return_value = 1
    with pytest.raises(ValidationError):
        UserService(repo).update_user(admin, 5, "A", "B", "a@example.com", Role.USER)


def test_cannot_delete_self(admin):
    with pytest.raises(ValidationError):
        UserService(MagicMock()).delete_user(admin, admin.id)


def test_cannot_delete_last_admin(admin):
    repo = MagicMock()
    repo.get_by_id.return_value = make_user(9, Role.ADMIN)
    repo.count_admins.return_value = 1
    with pytest.raises(ValidationError):
        UserService(repo).delete_user(admin, 9)


def test_change_own_password_checks_current(user):
    from app.security.passwords import hash_password

    stored = make_user(user.id)
    stored.password_hash = hash_password("oldpass1")
    repo = MagicMock()
    repo.get_by_email.return_value = stored
    with pytest.raises(ValidationError):
        UserService(repo).change_own_password(user, "wrongold", "newpass1")
