"""Domain entities as dataclasses, plus row-mapping helpers (Data Mapper).

Repositories return these objects so the rest of the app never touches raw DB
rows. The ``from_row`` classmethods translate a ``RealDictCursor`` row (a dict)
into a typed entity.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from .enums import Role, UserStatus


def _initials(name: str, surname: str) -> str:
    a = (name or "").strip()
    b = (surname or "").strip()
    letters = (a[:1] + b[:1]).upper()
    return letters or "?"


@dataclass
class User:
    id: int
    name: str
    surname: str
    email: str
    role: Role
    status: UserStatus
    created_at: datetime | None = None
    password_hash: str | None = None  # only populated by auth lookups

    @property
    def full_name(self) -> str:
        return f"{self.name} {self.surname}".strip()

    @property
    def initials(self) -> str:
        return _initials(self.name, self.surname)

    @property
    def is_admin(self) -> bool:
        return self.role == Role.ADMIN

    @classmethod
    def from_row(cls, row: dict | None) -> "User | None":
        if row is None:
            return None
        return cls(
            id=row["id"],
            name=row["name"],
            surname=row["surname"],
            email=row["email"],
            role=Role(row["role"]),
            status=UserStatus(row["status"]),
            created_at=row.get("created_at"),
            password_hash=row.get("password_hash"),
        )


@dataclass
class Workspace:
    id: int
    name: str
    created_by_id: int
    created_at: datetime | None = None

    @classmethod
    def from_row(cls, row: dict | None) -> "Workspace | None":
        if row is None:
            return None
        return cls(
            id=row["id"],
            name=row["name"],
            created_by_id=row["created_by_id"],
            created_at=row.get("created_at"),
        )


@dataclass
class Channel:
    id: int
    workspace_id: int
    name: str
    created_by_id: int | None = None
    created_at: datetime | None = None
    unread: int = 0

    @classmethod
    def from_row(cls, row: dict | None) -> "Channel | None":
        if row is None:
            return None
        return cls(
            id=row["id"],
            workspace_id=row["workspace_id"],
            name=row["name"],
            created_by_id=row.get("created_by_id"),
            created_at=row.get("created_at"),
            unread=row.get("unread", 0) or 0,
        )


@dataclass
class DirectChat:
    id: int
    workspace_id: int
    user_a_id: int
    user_b_id: int
    created_at: datetime | None = None
    other_user: User | None = None
    unread: int = 0

    @classmethod
    def from_row(cls, row: dict | None) -> "DirectChat | None":
        if row is None:
            return None
        other = None
        if "other_id" in row and row["other_id"] is not None:
            other = User(
                id=row["other_id"],
                name=row["other_name"],
                surname=row["other_surname"],
                email=row.get("other_email", ""),
                role=Role.USER,
                status=UserStatus(row["other_status"]),
            )
        return cls(
            id=row["id"],
            workspace_id=row["workspace_id"],
            user_a_id=row["user_a_id"],
            user_b_id=row["user_b_id"],
            created_at=row.get("created_at"),
            other_user=other,
            unread=row.get("unread", 0) or 0,
        )


@dataclass
class Attachment:
    id: int
    message_id: int
    file_name: str
    mime_type: str
    file_size: int
    created_at: datetime | None = None

    @classmethod
    def from_row(cls, row: dict | None) -> "Attachment | None":
        if row is None:
            return None
        return cls(
            id=row["id"],
            message_id=row["message_id"],
            file_name=row["file_name"],
            mime_type=row["mime_type"],
            file_size=row["file_size"],
            created_at=row.get("created_at"),
        )


@dataclass
class Message:
    id: int
    author_id: int
    body: str
    is_edited: bool
    is_deleted: bool
    created_at: datetime | None = None
    edited_at: datetime | None = None
    channel_id: int | None = None
    direct_chat_id: int | None = None
    author_name: str = ""
    author_surname: str = ""
    author_status: UserStatus = UserStatus.OFFLINE
    attachments: list[Attachment] = field(default_factory=list)

    @property
    def author_full_name(self) -> str:
        return f"{self.author_name} {self.author_surname}".strip()

    @property
    def author_initials(self) -> str:
        return _initials(self.author_name, self.author_surname)

    @classmethod
    def from_row(cls, row: dict | None) -> "Message | None":
        if row is None:
            return None
        return cls(
            id=row["id"],
            author_id=row["author_id"],
            body=row["body"],
            is_edited=row["is_edited"],
            is_deleted=row["is_deleted"],
            created_at=row.get("created_at"),
            edited_at=row.get("edited_at"),
            channel_id=row.get("channel_id"),
            direct_chat_id=row.get("direct_chat_id"),
            author_name=row.get("author_name", ""),
            author_surname=row.get("author_surname", ""),
            author_status=UserStatus(row.get("author_status", "offline")),
        )
