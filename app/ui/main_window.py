"""Main application window: workspaces, channels, direct messages and chat."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QCursor, QIcon
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..domain.enums import UserStatus
from ..domain.models import Channel, DirectChat, Message, User, Workspace
from ..realtime.poller import MessagePoller
from ..services.container import Services
from .dialogs import AdminUsersDialog, MembersDialog, ProfileDialog, UserPickerDialog
from .helpers import confirm, make_avatar, show_error, status_dot, status_tooltip
from .qt_relay import QtBusRelay
from .widgets import Composer, MessageListView


class MainWindow(QMainWindow):
    logged_out = Signal()

    def __init__(self, services: Services, relay: QtBusRelay, poller: MessagePoller) -> None:
        super().__init__()
        self.services = services
        self.session = services.session
        self.relay = relay
        self.poller = poller

        self.current_workspace: Workspace | None = None
        self.current_kind: str | None = None
        self.current_conv = None
        self._channel_items: dict[int, QListWidgetItem] = {}
        self._dm_items: dict[int, QListWidgetItem] = {}
        self._messages_by_id: dict[int, Message] = {}
        self._presence: dict[int, UserStatus] = {}

        self.setWindowTitle("Komunikator")
        self.resize(1080, 720)
        self._build_ui()

        relay.messages_arrived.connect(self._on_messages_arrived)
        relay.messages_updated.connect(self._on_messages_updated)
        relay.unread_updated.connect(self._on_unread_updated)
        relay.workspaces_changed.connect(self._on_workspaces_changed)
        relay.channels_changed.connect(self._on_channels_changed)
        relay.direct_chats_changed.connect(self._on_direct_chats_changed)
        relay.presence_changed.connect(self._on_presence)
        relay.error.connect(lambda msg: self.statusBar().showMessage(f"Sync error: {msg}", 5000))

    @property
    def actor(self) -> User:
        return self.session.user

    # ---- UI construction ----------------------------------------------------
    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        root.addWidget(self._build_topbar())

        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)
        body.addWidget(self._build_sidebar())
        body.addWidget(self._build_chat(), stretch=1)
        body_widget = QWidget()
        body_widget.setLayout(body)
        root.addWidget(body_widget, stretch=1)

    def _build_topbar(self) -> QWidget:
        bar = QFrame()
        bar.setObjectName("TopBar")
        bar.setFixedHeight(56)
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(12, 8, 12, 8)

        self.topbar_avatar = QLabel()
        self.topbar_avatar.setFixedSize(34, 34)
        layout.addWidget(self.topbar_avatar)
        self.topbar_name = QLabel()
        layout.addWidget(self.topbar_name)
        layout.addStretch(1)

        layout.addWidget(QLabel("Status:"))
        self.status_combo = QComboBox()
        for status in UserStatus:
            self.status_combo.addItem(status.label, status)
        self.status_combo.currentIndexChanged.connect(self._on_status_changed)
        layout.addWidget(self.status_combo)

        profile_btn = QPushButton("Profile")
        profile_btn.clicked.connect(self._open_profile)
        layout.addWidget(profile_btn)

        self.admin_btn = QPushButton("Personnel")
        self.admin_btn.clicked.connect(self._open_admin)
        layout.addWidget(self.admin_btn)

        logout_btn = QPushButton("Log out")
        logout_btn.clicked.connect(self._logout)
        layout.addWidget(logout_btn)
        return bar

    def _build_sidebar(self) -> QWidget:
        panel = QFrame()
        panel.setObjectName("Sidebar")
        panel.setFixedWidth(264)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)

        ws_row = QHBoxLayout()
        self.ws_combo = QComboBox()
        self.ws_combo.currentIndexChanged.connect(self._on_workspace_changed)
        ws_row.addWidget(self.ws_combo, stretch=1)
        ws_menu_btn = QPushButton("⋯")
        ws_menu_btn.setFixedWidth(34)
        ws_menu_btn.clicked.connect(self._open_workspace_menu)
        ws_row.addWidget(ws_menu_btn)
        layout.addLayout(ws_row)

        new_ws = QPushButton("＋ New workspace")
        new_ws.setObjectName("Ghost")
        new_ws.clicked.connect(self._create_workspace)
        layout.addWidget(new_ws)

        layout.addWidget(self._section_header("CHANNELS", self._create_channel))
        self.channels_list = QListWidget()
        self.channels_list.itemClicked.connect(self._on_channel_clicked)
        self.channels_list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.channels_list.customContextMenuRequested.connect(self._channel_context_menu)
        layout.addWidget(self.channels_list, stretch=1)

        layout.addWidget(self._section_header("DIRECT MESSAGES", self._start_dm))
        self.dms_list = QListWidget()
        self.dms_list.itemClicked.connect(self._on_dm_clicked)
        self.dms_list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.dms_list.customContextMenuRequested.connect(self._dm_context_menu)
        layout.addWidget(self.dms_list, stretch=1)
        return panel

    def _section_header(self, title: str, on_add) -> QWidget:
        row = QWidget()
        layout = QHBoxLayout(row)
        layout.setContentsMargins(2, 6, 2, 0)
        label = QLabel(title)
        label.setObjectName("Muted")
        layout.addWidget(label)
        layout.addStretch(1)
        add = QPushButton("＋")
        add.setObjectName("Link")
        add.setFixedWidth(26)
        add.clicked.connect(on_add)
        layout.addWidget(add)
        return row

    def _build_chat(self) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        header = QFrame()
        header.setObjectName("TopBar")
        header.setFixedHeight(48)
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(16, 6, 16, 6)
        self.header_title = QLabel("Select a conversation")
        self.header_title.setObjectName("H2")
        header_layout.addWidget(self.header_title)
        header_layout.addStretch(1)
        layout.addWidget(header)

        self.msg_view = MessageListView()
        self.msg_view.edit_requested.connect(self._edit_message)
        self.msg_view.delete_requested.connect(self._delete_message)
        self.msg_view.download_requested.connect(self._download_attachment)
        layout.addWidget(self.msg_view, stretch=1)

        composer_wrap = QWidget()
        composer_layout = QVBoxLayout(composer_wrap)
        composer_layout.setContentsMargins(12, 6, 12, 12)
        self.composer = Composer(self.services.settings.max_attachment_mb)
        self.composer.send.connect(self._on_send)
        composer_layout.addWidget(self.composer)
        self.composer_wrap = composer_wrap
        self.composer_wrap.setVisible(False)
        layout.addWidget(composer_wrap)
        return panel

    # ---- session bootstrap --------------------------------------------------
    def start_session(self) -> None:
        """Called once after login to initialise everything for the current user."""
        self._refresh_topbar()
        self.admin_btn.setVisible(self.session.is_admin)
        self.msg_view.configure(self.actor.id, self.session.is_admin)
        self.poller.configure(self.actor.id, None)
        self.poller.start()
        self._reload_workspaces(select_id=None)

    def _refresh_topbar(self) -> None:
        user = self.actor
        self.topbar_avatar.setPixmap(make_avatar(user.initials, 32, status=user.status))
        self.topbar_name.setText(f"<b>{user.full_name}</b>  <span style='color:#9aa0aa;'>{user.role.label}</span>")
        tip = status_tooltip(user.status, user.full_name)
        self.topbar_avatar.setToolTip(tip)
        self.topbar_name.setToolTip(tip)
        self.status_combo.blockSignals(True)
        index = self.status_combo.findData(user.status)
        if index >= 0:
            self.status_combo.setCurrentIndex(index)
        self.status_combo.blockSignals(False)

    # ---- workspaces ---------------------------------------------------------
    def _reload_workspaces(self, select_id: int | None) -> None:
        workspaces = self.services.workspaces.list_my_workspaces(self.actor)
        self.ws_combo.blockSignals(True)
        self.ws_combo.clear()
        for ws in workspaces:
            self.ws_combo.addItem(ws.name, ws)
        self.ws_combo.blockSignals(False)

        if not workspaces:
            self.current_workspace = None
            self.poller.set_workspace(None)
            self._clear_conversation()
            self.channels_list.clear()
            self.dms_list.clear()
            self.header_title.setText("Create a workspace to get started")
            return

        target = 0
        if select_id is not None:
            for i, ws in enumerate(workspaces):
                if ws.id == select_id:
                    target = i
                    break
        self.ws_combo.setCurrentIndex(target)
        self._activate_workspace(workspaces[target])

    def _on_workspace_changed(self, index: int) -> None:
        ws = self.ws_combo.itemData(index)
        if ws is not None:
            self._activate_workspace(ws)

    def _activate_workspace(self, workspace: Workspace) -> None:
        self.current_workspace = workspace
        self.poller.set_workspace(workspace.id)
        self._clear_conversation()
        self._refresh_sidebar()

    def _open_workspace_menu(self) -> None:
        if self.current_workspace is None:
            return
        ws = self.current_workspace
        can_manage = self.services.workspaces.can_manage(self.actor, ws)
        menu = QMenu(self)
        menu.addAction("Members…", lambda: self._open_members(ws))
        if can_manage:
            menu.addAction("Rename workspace…", lambda: self._rename_workspace(ws))
            menu.addAction("Delete workspace…", lambda: self._delete_workspace(ws))
        else:
            menu.addAction("Leave workspace…", lambda: self._leave_workspace(ws))
        menu.exec(QCursor.pos())

    def _create_workspace(self) -> None:
        name, ok = QInputDialog.getText(self, "New workspace", "Workspace name:")
        if not ok:
            return
        try:
            ws = self.services.workspaces.create_workspace(self.actor, name)
        except Exception as exc:
            show_error(self, exc)
            return
        self._reload_workspaces(select_id=ws.id)

    def _rename_workspace(self, ws: Workspace) -> None:
        name, ok = QInputDialog.getText(self, "Rename workspace", "New name:", text=ws.name)
        if not ok:
            return
        try:
            self.services.workspaces.rename_workspace(self.actor, ws.id, name)
        except Exception as exc:
            show_error(self, exc)
            return
        self._reload_workspaces(select_id=ws.id)

    def _delete_workspace(self, ws: Workspace) -> None:
        if not confirm(self, f"Delete workspace '{ws.name}' and everything in it?"):
            return
        try:
            self.services.workspaces.delete_workspace(self.actor, ws.id)
        except Exception as exc:
            show_error(self, exc)
            return
        self._reload_workspaces(select_id=None)

    def _leave_workspace(self, ws: Workspace) -> None:
        if not confirm(self, f"Leave workspace '{ws.name}'?"):
            return
        try:
            self.services.workspaces.leave_workspace(self.actor, ws.id)
        except Exception as exc:
            show_error(self, exc)
            return
        self._reload_workspaces(select_id=None)

    def _open_members(self, ws: Workspace) -> None:
        MembersDialog(self.services, self.actor, ws, self).exec()
        self._refresh_sidebar()

    # ---- sidebar (channels + DMs) ------------------------------------------
    def _refresh_sidebar(self) -> None:
        if self.current_workspace is None:
            return
        ws = self.current_workspace
        self.channels_list.clear()
        self.dms_list.clear()
        self._channel_items.clear()
        self._dm_items.clear()

        for channel in self.services.channels.list_channels(self.actor, ws.id):
            item = QListWidgetItem()
            item.setData(Qt.UserRole, channel)
            self.channels_list.addItem(item)
            self._channel_items[channel.id] = item
            self._set_channel_label(channel, 0)

        for dm in self.services.messaging.list_direct_chats(self.actor, ws.id):
            item = QListWidgetItem()
            item.setData(Qt.UserRole, dm)
            self.dms_list.addItem(item)
            self._dm_items[dm.id] = item
            self._set_dm_label(dm, 0)

        # Prime unread badges immediately (the poller refreshes them afterwards).
        try:
            self._apply_unreads(
                self.services.read_states.channel_unreads(self.actor.id, ws.id),
                self.services.read_states.dm_unreads(self.actor.id, ws.id),
            )
        except Exception:
            pass

    def _set_channel_label(self, channel: Channel, unread: int) -> None:
        item = self._channel_items.get(channel.id)
        if item is None:
            return
        text = f"#  {channel.name}"
        if unread > 0:
            text += f"     • {unread}"
        item.setText(text)

    def _set_dm_label(self, dm: DirectChat, unread: int) -> None:
        item = self._dm_items.get(dm.id)
        if item is None:
            return
        name = dm.other_user.full_name if dm.other_user else "Direct message"
        text = name
        if unread > 0:
            text += f"     • {unread}"
        item.setText(text)
        if dm.other_user is not None:
            item.setIcon(QIcon(status_dot(dm.other_user.status, 12)))
            item.setToolTip(status_tooltip(dm.other_user.status, dm.other_user.full_name))

    def _apply_unreads(self, channel_unreads: dict, dm_unreads: dict) -> None:
        for cid, item in self._channel_items.items():
            channel = item.data(Qt.UserRole)
            active = self.current_kind == "channel" and self.current_conv and self.current_conv.id == cid
            self._set_channel_label(channel, 0 if active else channel_unreads.get(cid, 0))
        for did, item in self._dm_items.items():
            dm = item.data(Qt.UserRole)
            active = self.current_kind == "dm" and self.current_conv and self.current_conv.id == did
            self._set_dm_label(dm, 0 if active else dm_unreads.get(did, 0))

    def _create_channel(self) -> None:
        if self.current_workspace is None:
            show_error(self, ValueError("Select or create a workspace first."))
            return
        name, ok = QInputDialog.getText(self, "New channel", "Channel name:")
        if not ok:
            return
        try:
            channel = self.services.channels.create_channel(self.actor, self.current_workspace.id, name)
        except Exception as exc:
            show_error(self, exc)
            return
        self._refresh_sidebar()
        self._open_channel(channel)

    def _channel_context_menu(self, pos) -> None:
        item = self.channels_list.itemAt(pos)
        if item is None:
            return
        channel: Channel = item.data(Qt.UserRole)
        menu = QMenu(self)
        menu.addAction("Rename…", lambda: self._rename_channel(channel))
        menu.addAction("Delete…", lambda: self._delete_channel(channel))
        menu.exec(self.channels_list.mapToGlobal(pos))

    def _rename_channel(self, channel: Channel) -> None:
        name, ok = QInputDialog.getText(self, "Rename channel", "New name:", text=channel.name)
        if not ok:
            return
        try:
            self.services.channels.rename_channel(self.actor, channel.id, name)
        except Exception as exc:
            show_error(self, exc)
            return
        self._refresh_sidebar()

    def _delete_channel(self, channel: Channel) -> None:
        if not confirm(self, f"Delete channel '{channel.name}' and its messages?"):
            return
        try:
            self.services.channels.delete_channel(self.actor, channel.id)
        except Exception as exc:
            show_error(self, exc)
            return
        if self.current_kind == "channel" and self.current_conv and self.current_conv.id == channel.id:
            self._clear_conversation()
        self._refresh_sidebar()

    def _dm_context_menu(self, pos) -> None:
        # Deleting a conversation is an Administrator-only moderation action.
        if not self.session.is_admin:
            return
        item = self.dms_list.itemAt(pos)
        if item is None:
            return
        dm: DirectChat = item.data(Qt.UserRole)
        menu = QMenu(self)
        menu.addAction("Delete conversation…", lambda: self._delete_dm(dm))
        menu.exec(self.dms_list.mapToGlobal(pos))

    def _delete_dm(self, dm: DirectChat) -> None:
        name = dm.other_user.full_name if dm.other_user else "this conversation"
        if not confirm(self, f"Delete the conversation with {name} and all its messages?"):
            return
        try:
            self.services.messaging.delete_direct_chat(self.actor, dm.id)
        except Exception as exc:
            show_error(self, exc)
            return
        if self.current_kind == "dm" and self.current_conv and self.current_conv.id == dm.id:
            self._clear_conversation()
        self._refresh_sidebar()

    def _start_dm(self) -> None:
        if self.current_workspace is None:
            show_error(self, ValueError("Select or create a workspace first."))
            return
        members = [
            m for m in self.services.workspaces.list_members(self.actor, self.current_workspace.id)
            if m.id != self.actor.id
        ]

        def provider(query: str) -> list[User]:
            q = query.lower()
            return [m for m in members if q in m.full_name.lower() or q in m.email.lower()]

        picker = UserPickerDialog(provider, "Start a direct message", self, show_initial=True)
        if picker.exec() != QDialog.Accepted or picker.selected is None:
            return
        try:
            dm = self.services.messaging.start_direct_chat(
                self.actor, self.current_workspace.id, picker.selected.id
            )
        except Exception as exc:
            show_error(self, exc)
            return
        dm.other_user = picker.selected  # so the header/sidebar can show the name
        self._refresh_sidebar()
        self._open_dm(dm)

    # ---- conversations ------------------------------------------------------
    def _clear_conversation(self) -> None:
        self.current_kind = None
        self.current_conv = None
        self._messages_by_id.clear()
        self.msg_view.clear()
        self.composer_wrap.setVisible(False)
        self.header_title.setText("Select a conversation")
        self.poller.clear_active()

    def _on_channel_clicked(self, item: QListWidgetItem) -> None:
        self._open_channel(item.data(Qt.UserRole))

    def _on_dm_clicked(self, item: QListWidgetItem) -> None:
        self._open_dm(item.data(Qt.UserRole))

    def _open_channel(self, channel: Channel) -> None:
        try:
            messages = self.services.messaging.list_channel_messages(self.actor, channel.id)
        except Exception as exc:
            show_error(self, exc)
            return
        self.current_kind = "channel"
        self.current_conv = channel
        self.header_title.setText(f"#  {channel.name}")
        self._render_messages(messages)
        last_id = messages[-1].id if messages else 0
        edit_cursor = max((m.edited_at for m in messages if m.edited_at), default=None)
        self.poller.set_active_channel(channel.id, last_id, edit_cursor)
        self.composer_wrap.setVisible(True)
        self.composer.reset()
        self._set_channel_label(channel, 0)

    def _open_dm(self, dm: DirectChat) -> None:
        try:
            messages = self.services.messaging.list_dm_messages(self.actor, dm.id)
        except Exception as exc:
            show_error(self, exc)
            return
        self.current_kind = "dm"
        self.current_conv = dm
        name = dm.other_user.full_name if dm.other_user else "Direct message"
        self.header_title.setText(f"@  {name}")
        self._render_messages(messages)
        last_id = messages[-1].id if messages else 0
        edit_cursor = max((m.edited_at for m in messages if m.edited_at), default=None)
        self.poller.set_active_dm(dm.id, last_id, edit_cursor)
        self.composer_wrap.setVisible(True)
        self.composer.reset()
        self._set_dm_label(dm, 0)

    def _render_messages(self, messages: list[Message]) -> None:
        self._messages_by_id = {m.id: m for m in messages}
        self.msg_view.set_messages(messages)

    def _on_send(self, body: str, attachments: list) -> None:
        if self.current_conv is None:
            return
        try:
            if self.current_kind == "channel":
                message = self.services.messaging.send_channel_message(
                    self.actor, self.current_conv.id, body, attachments
                )
            else:
                message = self.services.messaging.send_dm_message(
                    self.actor, self.current_conv.id, body, attachments
                )
        except Exception as exc:
            show_error(self, exc)
            return
        self._messages_by_id[message.id] = message
        self.msg_view.append_messages([message])
        self.poller.note_seen(message.id)
        self.composer.reset()

    def _reload_current(self) -> None:
        if self.current_kind == "channel" and self.current_conv:
            self._open_channel(self.current_conv)
        elif self.current_kind == "dm" and self.current_conv:
            self._open_dm(self.current_conv)

    def _edit_message(self, message_id: int) -> None:
        message = self._messages_by_id.get(message_id)
        if message is None:
            return
        text, ok = QInputDialog.getMultiLineText(self, "Edit message", "Message:", message.body)
        if not ok:
            return
        try:
            self.services.messaging.edit_message(self.actor, message_id, text)
        except Exception as exc:
            show_error(self, exc)
            return
        self._reload_current()

    def _delete_message(self, message_id: int) -> None:
        if not confirm(self, "Delete this message?"):
            return
        try:
            self.services.messaging.delete_message(self.actor, message_id)
        except Exception as exc:
            show_error(self, exc)
            return
        self._reload_current()

    def _download_attachment(self, attachment_id: int) -> None:
        try:
            file_name, data = self.services.messaging.download_attachment(attachment_id)
        except Exception as exc:
            show_error(self, exc)
            return
        target, _ = QFileDialog.getSaveFileName(self, "Save attachment", file_name)
        if not target:
            return
        try:
            Path(target).write_bytes(data)
            self.statusBar().showMessage(f"Saved to {target}", 4000)
        except OSError as exc:
            show_error(self, exc)

    # ---- realtime callbacks (run on the GUI thread) -------------------------
    def _on_messages_arrived(self, payload: dict) -> None:
        if self.current_conv is None or payload.get("kind") != self.current_kind:
            return
        if payload.get("conv_id") != self.current_conv.id:
            return
        messages: list[Message] = payload.get("messages", [])
        for message in messages:
            self._messages_by_id[message.id] = message
        self.msg_view.append_messages(messages)
        # We are looking at this conversation, so mark it read.
        if self.current_kind == "channel":
            self.services.messaging.mark_channel_read(self.actor, self.current_conv.id)
        else:
            self.services.messaging.mark_dm_read(self.actor, self.current_conv.id)

    def _on_messages_updated(self, payload: dict) -> None:
        """A message was edited or deleted on another instance — refresh it in place."""
        if self.current_conv is None or payload.get("kind") != self.current_kind:
            return
        if payload.get("conv_id") != self.current_conv.id:
            return
        messages: list[Message] = payload.get("messages", [])
        for message in messages:
            self._messages_by_id[message.id] = message
        self.msg_view.update_messages(messages)

    def _on_unread_updated(self, payload: dict) -> None:
        self._apply_unreads(payload.get("channels", {}), payload.get("dms", {}))

    def _on_presence(self, payload: dict) -> None:
        """Live activity statuses arrived — refresh every avatar dot in place."""
        # Coerce defensively: enum values must stay UserStatus (need .dot_color).
        presence = {int(uid): UserStatus(st) for uid, st in payload.get("users", {}).items()}
        self._presence = presence

        # Our own status (e.g. changed from another instance) → top bar.
        own = presence.get(self.actor.id)
        if own is not None and own != self.actor.status:
            self.actor.status = own
            self._refresh_topbar()

        # Direct-message rows: update the dot/tooltip without touching the unread badge.
        for item in self._dm_items.values():
            dm: DirectChat = item.data(Qt.UserRole)
            if dm.other_user is None:
                continue
            status = presence.get(dm.other_user.id)
            if status is not None and status != dm.other_user.status:
                dm.other_user.status = status
                item.setIcon(QIcon(status_dot(status, 12)))
                item.setToolTip(status_tooltip(status, dm.other_user.full_name))

        # Message author avatars in the open conversation.
        self.msg_view.apply_presence(presence)

    def _on_workspaces_changed(self, workspaces: list[Workspace]) -> None:
        """Another instance added/renamed/deleted a workspace (or our membership
        changed). Refresh the picker, keeping the active workspace selected."""
        current_id = self.current_workspace.id if self.current_workspace else None
        ids = [ws.id for ws in workspaces]

        # Nothing active yet, or the active workspace vanished → let the normal
        # reload pick a valid one (it also rebuilds the sidebar / clears chat).
        if current_id is None or current_id not in ids:
            self._reload_workspaces(select_id=current_id if current_id in ids else None)
            return

        # Active workspace still exists → just refresh the combo in place so a
        # rename/new/removed entry shows, without disturbing the open conversation.
        self.ws_combo.blockSignals(True)
        self.ws_combo.clear()
        target = 0
        for i, ws in enumerate(workspaces):
            self.ws_combo.addItem(ws.name, ws)
            if ws.id == current_id:
                target = i
                self.current_workspace = ws  # keep the (possibly renamed) object fresh
        self.ws_combo.setCurrentIndex(target)
        self.ws_combo.blockSignals(False)

    def _on_channels_changed(self, payload: dict) -> None:
        """Another instance added/renamed/deleted a channel in our workspace."""
        if self.current_workspace is None:
            return
        if payload.get("workspace_id") != self.current_workspace.id:
            return
        open_channel_id = (
            self.current_conv.id
            if self.current_kind == "channel" and self.current_conv is not None
            else None
        )
        self._refresh_sidebar()
        if open_channel_id is not None and open_channel_id not in self._channel_items:
            # the channel we were viewing was deleted elsewhere
            self._clear_conversation()
        elif open_channel_id is not None:
            self._channel_items[open_channel_id].setSelected(True)

    def _on_direct_chats_changed(self, payload: dict) -> None:
        """Another instance started/deleted a direct chat in our workspace."""
        if self.current_workspace is None:
            return
        if payload.get("workspace_id") != self.current_workspace.id:
            return
        open_dm_id = (
            self.current_conv.id
            if self.current_kind == "dm" and self.current_conv is not None
            else None
        )
        self._refresh_sidebar()
        if open_dm_id is not None and open_dm_id not in self._dm_items:
            # the conversation we were viewing was deleted elsewhere
            self._clear_conversation()
        elif open_dm_id is not None:
            self._dm_items[open_dm_id].setSelected(True)

    # ---- top bar actions ----------------------------------------------------
    def _on_status_changed(self, index: int) -> None:
        data = self.status_combo.itemData(index)
        if data is None:
            return
        # Qt stores the str-subclass enum as a plain str, so coerce it back.
        status = UserStatus(data)
        try:
            self.services.users.set_status(self.actor, status)
            self.actor.status = status
            self.topbar_avatar.setPixmap(make_avatar(self.actor.initials, 32, status=status))
            tip = status_tooltip(status, self.actor.full_name)
            self.topbar_avatar.setToolTip(tip)
            self.topbar_name.setToolTip(tip)
        except Exception as exc:
            show_error(self, exc)

    def _open_profile(self) -> None:
        dialog = ProfileDialog(self.services, self.actor, self)
        dialog.exec()
        if dialog.updated_user is not None:
            self.session.user = dialog.updated_user
            self._refresh_topbar()

    def _open_admin(self) -> None:
        AdminUsersDialog(self.services, self.actor, self).exec()

    def _logout(self) -> None:
        if not confirm(self, "Log out?"):
            return
        try:
            self.services.auth.logout(self.actor.id)
        except Exception:
            pass
        self.poller.clear_active()
        self.poller.set_workspace(None)
        self.logged_out.emit()

    def closeEvent(self, event) -> None:
        try:
            if self.session.user is not None:
                self.services.auth.logout(self.actor.id)
        except Exception:
            pass
        self.poller.stop()
        super().closeEvent(event)
