"""Background message poller — the PDF's "Threading" requirement.

A daemon ``threading.Thread`` wakes every ``interval`` seconds and:
  * fetches messages newer than the last seen id in the open conversation,
  * recomputes unread counts for the active workspace,
  * re-lists the user's workspaces, and
  * re-lists the active workspace's channels,
publishing each onto the :class:`EventBus`. The GUI never blocks on the network.

The workspace/channel lists are published only when they actually change (a cheap
``(id, name)`` signature is compared against the last one), so other instances'
additions, renames and deletions appear live without rebuilding the sidebar on
every tick.

Shared mutable state (the active target) is guarded by a lock because it is read
by the worker thread and written by the GUI thread.
"""
from __future__ import annotations

import threading

from .events import EventBus, Events


class MessagePoller:
    def __init__(self, services, bus: EventBus, interval: float = 2.5) -> None:
        self.services = services
        self.bus = bus
        self.interval = max(0.5, float(interval))

        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

        self._user_id: int | None = None
        self._workspace_id: int | None = None
        self._kind: str | None = None  # "channel" | "dm"
        self._conv_id: int | None = None
        self._last_id: int = 0
        # newest edited_at delivered for the open conversation; edits/deletes with
        # a newer edited_at are pushed as updates. ``None`` = none seen yet.
        self._edit_cursor = None

        # last published signatures for the workspace / channel / DM lists;
        # ``None`` forces a fresh publish on the next tick.
        self._ws_sig = None
        self._ch_sig = None
        self._dm_sig = None
        self._presence_sig = None

    # ---- configuration (called from the GUI thread) -------------------------
    def configure(self, user_id: int, workspace_id: int | None) -> None:
        with self._lock:
            self._user_id = user_id
            self._workspace_id = workspace_id
            self._ws_sig = None
            self._ch_sig = None
            self._dm_sig = None

    def set_workspace(self, workspace_id: int | None) -> None:
        with self._lock:
            self._workspace_id = workspace_id
            self._ch_sig = None  # re-publish channels for the new workspace
            self._dm_sig = None  # re-publish DMs for the new workspace

    def set_active_channel(self, channel_id: int, last_id: int, edit_cursor=None) -> None:
        with self._lock:
            self._kind, self._conv_id, self._last_id = "channel", channel_id, last_id or 0
            self._edit_cursor = edit_cursor

    def set_active_dm(self, dm_id: int, last_id: int, edit_cursor=None) -> None:
        with self._lock:
            self._kind, self._conv_id, self._last_id = "dm", dm_id, last_id or 0
            self._edit_cursor = edit_cursor

    def clear_active(self) -> None:
        with self._lock:
            self._kind, self._conv_id, self._last_id = None, None, 0
            self._edit_cursor = None

    def note_seen(self, message_id: int) -> None:
        """Advance the cursor past a message the GUI already rendered (e.g. one
        the user just sent), so it is not re-delivered as 'new'."""
        with self._lock:
            if message_id > self._last_id:
                self._last_id = message_id

    # ---- lifecycle ----------------------------------------------------------
    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="message-poller", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        thread = self._thread
        if thread and thread.is_alive():
            thread.join(timeout=2)

    # ---- worker loop --------------------------------------------------------
    def _run(self) -> None:
        while not self._stop.is_set():
            try:
                self._tick()
            except Exception as exc:  # never let the thread die on a transient error
                self.bus.publish(Events.ERROR, str(exc))
            self._stop.wait(self.interval)

    def _snapshot(self):
        with self._lock:
            return (
                self._user_id, self._workspace_id, self._kind,
                self._conv_id, self._last_id, self._edit_cursor,
            )

    def _tick(self) -> None:
        user_id, workspace_id, kind, conv_id, last_id, edit_cursor = self._snapshot()
        if user_id is None:
            return

        if kind == "channel" and conv_id is not None:
            self._emit_new("channel", conv_id, self.services.messaging.new_channel_messages(conv_id, last_id))
            self._sync_updates("channel", conv_id, edit_cursor)
        elif kind == "dm" and conv_id is not None:
            self._emit_new("dm", conv_id, self.services.messaging.new_dm_messages(conv_id, last_id))
            self._sync_updates("dm", conv_id, edit_cursor)

        if workspace_id is not None:
            self.bus.publish(
                Events.UNREAD,
                {
                    "channels": self.services.read_states.channel_unreads(user_id, workspace_id),
                    "dms": self.services.read_states.dm_unreads(user_id, workspace_id),
                },
            )

        # Live activity statuses (presence) for every user — drives avatar dots.
        self._sync_presence()

        # Workspace + channel + DM lists can change from any instance.
        self._sync_workspaces(user_id)
        if workspace_id is not None:
            self._sync_channels(workspace_id)
            self._sync_dms(user_id, workspace_id)

    def _sync_workspaces(self, user_id: int) -> None:
        """Publish the user's workspace list when it differs from last time."""
        try:
            workspaces = self.services.workspace_repo.list_for_user(user_id)
        except Exception as exc:
            self.bus.publish(Events.ERROR, str(exc))
            return
        signature = tuple((w.id, w.name) for w in workspaces)
        if self._changed("_ws_sig", signature):
            self.bus.publish(Events.WORKSPACES, list(workspaces))

    def _sync_channels(self, workspace_id: int) -> None:
        """Publish the active workspace's channel list when it changes."""
        try:
            channels = self.services.channel_repo.list_for_workspace(workspace_id)
        except Exception as exc:
            self.bus.publish(Events.ERROR, str(exc))
            return
        signature = (workspace_id, tuple((c.id, c.name) for c in channels))
        if self._changed("_ch_sig", signature):
            self.bus.publish(
                Events.CHANNELS, {"workspace_id": workspace_id, "channels": list(channels)}
            )

    def _sync_dms(self, user_id: int, workspace_id: int) -> None:
        """Publish the user's direct chats for the active workspace when they change
        (e.g. an Administrator deleted a conversation from another instance)."""
        try:
            dms = self.services.direct_chat_repo.list_for_user(workspace_id, user_id)
        except Exception as exc:
            self.bus.publish(Events.ERROR, str(exc))
            return
        signature = (
            workspace_id,
            tuple((d.id, d.other_user.full_name if d.other_user else "") for d in dms),
        )
        if self._changed("_dm_sig", signature):
            self.bus.publish(
                Events.DIRECT_CHATS, {"workspace_id": workspace_id, "direct_chats": list(dms)}
            )

    def _sync_presence(self) -> None:
        """Publish every user's activity status when any of them changes, so all
        avatar dots (sidebar, messages, top bar) update live across instances."""
        try:
            statuses = self.services.user_repo.list_statuses()
        except Exception as exc:
            self.bus.publish(Events.ERROR, str(exc))
            return
        signature = tuple(sorted((uid, s.value) for uid, s in statuses.items()))
        if self._changed("_presence_sig", signature):
            # Wrap under a string key: a Qt Signal(dict) marshals the top-level
            # dict as a QVariantMap, which requires string keys (ours are ints).
            self.bus.publish(Events.PRESENCE, {"users": statuses})

    def _changed(self, attr: str, signature) -> bool:
        """Atomically compare-and-store a list signature; True if it changed."""
        with self._lock:
            if getattr(self, attr) == signature:
                return False
            setattr(self, attr, signature)
            return True

    def _sync_updates(self, kind: str, conv_id: int, edit_cursor) -> None:
        """Detect messages edited/deleted (from any instance) since the cursor and
        push them so the GUI re-renders those rows in place."""
        try:
            if kind == "channel":
                messages = self.services.messaging.modified_channel_messages(conv_id, edit_cursor)
            else:
                messages = self.services.messaging.modified_dm_messages(conv_id, edit_cursor)
            if not messages:
                return
            newest = max(m.edited_at for m in messages)
        except Exception as exc:
            self.bus.publish(Events.ERROR, str(exc))
            return
        with self._lock:
            # Drop if the user switched conversation meanwhile.
            if self._kind != kind or self._conv_id != conv_id:
                return
            if self._edit_cursor is None or newest > self._edit_cursor:
                self._edit_cursor = newest
        self.bus.publish(
            Events.MESSAGE_UPDATES, {"kind": kind, "conv_id": conv_id, "messages": messages}
        )

    def _emit_new(self, kind: str, conv_id: int, messages: list) -> None:
        if not messages:
            return
        max_id = max(m.id for m in messages)
        with self._lock:
            # Only advance if the user hasn't switched conversation meanwhile.
            if self._kind == kind and self._conv_id == conv_id and max_id > self._last_id:
                self._last_id = max_id
        self.bus.publish(Events.MESSAGES, {"kind": kind, "conv_id": conv_id, "messages": messages})
