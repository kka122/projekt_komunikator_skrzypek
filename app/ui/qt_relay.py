"""Bridges the framework-agnostic :class:`EventBus` to Qt signals.

The poller thread calls ``bus.publish(...)`` on its own thread; this relay turns
each publication into a Qt signal emission. Because Qt signal/slot connections
across threads default to *queued* delivery, the connected GUI slots always run
safely on the main thread.
"""
from __future__ import annotations

from PySide6.QtCore import QObject, Signal

from ..realtime.events import EventBus, Events


class QtBusRelay(QObject):
    messages_arrived = Signal(dict)
    messages_updated = Signal(dict)
    unread_updated = Signal(dict)
    workspaces_changed = Signal(list)
    channels_changed = Signal(dict)
    direct_chats_changed = Signal(dict)
    presence_changed = Signal(dict)
    error = Signal(str)

    def __init__(self, bus: EventBus) -> None:
        super().__init__()
        bus.subscribe(Events.MESSAGES, self.messages_arrived.emit)
        bus.subscribe(Events.MESSAGE_UPDATES, self.messages_updated.emit)
        bus.subscribe(Events.UNREAD, self.unread_updated.emit)
        bus.subscribe(Events.WORKSPACES, self.workspaces_changed.emit)
        bus.subscribe(Events.CHANNELS, self.channels_changed.emit)
        bus.subscribe(Events.DIRECT_CHATS, self.direct_chats_changed.emit)
        bus.subscribe(Events.PRESENCE, self.presence_changed.emit)
        bus.subscribe(Events.ERROR, self.error.emit)
