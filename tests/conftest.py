from __future__ import annotations

import pytest

from app.domain.enums import Role
from tests.factories import make_user


@pytest.fixture
def admin():
    return make_user(1, Role.ADMIN, "Admin", "One", "admin@example.com")


@pytest.fixture
def user():
    return make_user(2, Role.USER, "Reg", "User", "reg@example.com")
