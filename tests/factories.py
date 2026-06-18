"""Tiny object factories for tests."""
from __future__ import annotations

from app.domain.enums import Role, UserStatus
from app.domain.models import Channel, Message, User, Workspace


def make_user(
    id: int = 1,
    role: Role = Role.USER,
    name: str = "Test",
    surname: str = "User",
    email: str = "test@example.com",
) -> User:
    return User(
        id=id, name=name, surname=surname, email=email, role=role, status=UserStatus.ONLINE
    )


def make_channel(id: int = 1, workspace_id: int = 1, name: str = "general", created_by_id: int = 1) -> Channel:
    return Channel(id=id, workspace_id=workspace_id, name=name, created_by_id=created_by_id)


def make_workspace(id: int = 1, name: str = "Acme", created_by_id: int = 1) -> Workspace:
    return Workspace(id=id, name=name, created_by_id=created_by_id)


def make_message(
    id: int = 1, author_id: int = 1, body: str = "hi", channel_id: int | None = 1, direct_chat_id: int | None = None
) -> Message:
    return Message(
        id=id,
        author_id=author_id,
        body=body,
        is_edited=False,
        is_deleted=False,
        channel_id=channel_id,
        direct_chat_id=direct_chat_id,
    )
