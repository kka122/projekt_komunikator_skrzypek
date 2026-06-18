from __future__ import annotations

from enum import Enum


class Role(str, Enum):
    ADMIN = "admin"
    USER = "user"

    @property
    def label(self) -> str:
        return {"admin": "Administrator", "user": "User"}[self.value]


class UserStatus(str, Enum):
    ONLINE = "online"
    AWAY = "away"
    MEETING = "meeting"
    DO_NOT_DISTURB = "do_not_disturb"
    OFFLINE = "offline"

    @property
    def label(self) -> str:
        return {
            "online": "Online",
            "away": "Away",
            "meeting": "In a meeting",
            "do_not_disturb": "Do not disturb",
            "offline": "Offline",
        }[self.value]

    @property
    def dot_color(self) -> str:
        return {
            "online": "#2bac76",
            "away": "#d9a441",
            "meeting": "#c0506b",
            "do_not_disturb": "#c0392b",
            "offline": "#8a8f98",
        }[self.value]
