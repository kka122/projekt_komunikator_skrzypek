from unittest.mock import MagicMock

import pytest

from app.domain.errors import AuthError, ConflictError, ValidationError
from app.security.passwords import hash_password
from app.services.auth_service import AuthService
from tests.factories import make_user


def test_register_hashes_password_and_creates_user():
    repo = MagicMock()
    repo.email_exists.return_value = False
    repo.create.return_value = make_user()
    AuthService(repo).register("Jan", "Kowalski", "jan@example.com", "secret1")
    repo.create.assert_called_once()
    password_hash_arg = repo.create.call_args[0][3]
    assert password_hash_arg != "secret1"  # plaintext is never stored


def test_register_rejects_duplicate_email():
    repo = MagicMock()
    repo.email_exists.return_value = True
    with pytest.raises(ConflictError):
        AuthService(repo).register("A", "B", "dup@example.com", "secret1")


def test_register_rejects_short_password():
    repo = MagicMock()
    repo.email_exists.return_value = False
    with pytest.raises(ValidationError):
        AuthService(repo).register("A", "B", "a@example.com", "123")


def test_login_success_sets_online_and_strips_hash():
    user = make_user()
    user.password_hash = hash_password("secret1")
    repo = MagicMock()
    repo.get_by_email.return_value = user
    result = AuthService(repo).login("test@example.com", "secret1")
    assert result.id == user.id
    assert result.password_hash is None
    repo.update_status.assert_called_once()


def test_login_wrong_password():
    user = make_user()
    user.password_hash = hash_password("secret1")
    repo = MagicMock()
    repo.get_by_email.return_value = user
    with pytest.raises(AuthError):
        AuthService(repo).login("test@example.com", "nope")


def test_login_unknown_email():
    repo = MagicMock()
    repo.get_by_email.return_value = None
    with pytest.raises(AuthError):
        AuthService(repo).login("ghost@example.com", "whatever")
