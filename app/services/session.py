"""Holds the currently signed-in user and the active workspace for the GUI."""
from __future__ import annotations

from dataclasses import dataclass

from ..domain.models import User, Workspace


@dataclass
class Session:
    user: User | None = None
    workspace: Workspace | None = None

    def sign_in(self, user: User) -> None:
        self.user = user

    def sign_out(self) -> None:
        self.user = None
        self.workspace = None

    @property
    def user_id(self) -> int | None:
        return self.user.id if self.user else None

    @property
    def is_admin(self) -> bool:
        return bool(self.user and self.user.is_admin)
