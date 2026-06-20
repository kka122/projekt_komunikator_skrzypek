"""A tiny thread-safe **Observer** (publish/subscribe) event bus.

The polling thread publishes events here; subscribers (in the GUI, via a Qt relay)
react. Keeping this independent of Qt makes the Observer pattern unit-testable
without spinning up a GUI.
"""
from __future__ import annotations

import threading
from collections import defaultdict
from typing import Any, Callable

Handler = Callable[[Any], None]


class Events:
    MESSAGES = "messages"              # payload: {"kind", "conv_id", "messages": list[Message]} (new)
    MESSAGE_UPDATES = "message_updates"  # payload: {"kind", "conv_id", "messages"} (edited/deleted)
    UNREAD = "unread"          # payload: {"channels": {id: n}, "dms": {id: n}}
    WORKSPACES = "workspaces"  # payload: list[Workspace] the user belongs to
    CHANNELS = "channels"      # payload: {"workspace_id": int, "channels": list[Channel]}
    DIRECT_CHATS = "direct_chats"  # payload: {"workspace_id": int, "direct_chats": list[DirectChat]}
    PRESENCE = "presence"      # payload: {"users": {user_id: UserStatus}} — live activity statuses
    ERROR = "error"            # payload: str


class EventBus:
    def __init__(self) -> None:
        self._subscribers: dict[str, list[Handler]] = defaultdict(list)
        self._lock = threading.Lock()

    def subscribe(self, event: str, handler: Handler) -> Callable[[], None]:
        with self._lock:
            self._subscribers[event].append(handler)
        return lambda: self.unsubscribe(event, handler)

    def unsubscribe(self, event: str, handler: Handler) -> None:
        with self._lock:
            handlers = self._subscribers.get(event, [])
            if handler in handlers:
                handlers.remove(handler)

    def publish(self, event: str, payload: Any = None) -> None:
        with self._lock:
            handlers = list(self._subscribers.get(event, []))
        for handler in handlers:
            handler(payload)
