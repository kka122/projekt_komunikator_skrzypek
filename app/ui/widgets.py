"""Chat widgets: a single message row, the scrolling message list, and the composer."""
from __future__ import annotations

import mimetypes
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMenu,
    QPushButton,
    QScrollArea,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from ..domain.enums import UserStatus
from ..domain.models import Message
from .helpers import format_time, human_size, make_avatar, status_tooltip


class MessageWidget(QFrame):
    edit_requested = Signal(int)
    delete_requested = Signal(int)
    download_requested = Signal(int)

    def __init__(self, message: Message, current_user_id: int, is_admin: bool, parent=None) -> None:
        super().__init__(parent)
        self.message = message
        self.setObjectName("MessageRow")
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self._show_menu)

        self._can_edit = (message.author_id == current_user_id or is_admin) and not message.is_deleted
        self._can_delete = (message.author_id == current_user_id or is_admin) and not message.is_deleted

        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 6, 8, 6)
        layout.setSpacing(10)

        self._author_id = message.author_id
        self._author_initials = message.author_initials
        self._author_name = message.author_full_name
        self._status = message.author_status

        self._avatar = QLabel()
        self._avatar.setFixedSize(38, 38)
        self._avatar.setAlignment(Qt.AlignTop)
        self._header = None  # set below; both carry the presence tooltip
        layout.addWidget(self._avatar, alignment=Qt.AlignTop)

        body_col = QVBoxLayout()
        body_col.setSpacing(2)
        layout.addLayout(body_col, stretch=1)

        header = QLabel()
        edited = "  (edited)" if message.is_edited and not message.is_deleted else ""
        header.setText(
            f"<b>{message.author_full_name}</b> "
            f"<span style='color:#9aa0aa;'>{format_time(message.created_at)}{edited}</span>"
        )
        self._header = header
        body_col.addWidget(header)

        self._render_status()

        text = QLabel()
        text.setWordWrap(True)
        text.setTextInteractionFlags(Qt.TextSelectableByMouse)
        if message.is_deleted:
            text.setText("<i style='color:#9aa0aa;'>message deleted</i>")
        else:
            text.setText(_escape(message.body))
        body_col.addWidget(text)

        for attachment in message.attachments:
            btn = QPushButton(f"📎 {attachment.file_name}  ({human_size(attachment.file_size)})")
            btn.setObjectName("Link")
            btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(lambda _=False, aid=attachment.id: self.download_requested.emit(aid))
            row = QHBoxLayout()
            row.addWidget(btn)
            row.addStretch(1)
            body_col.addLayout(row)

    @property
    def author_id(self) -> int:
        return self._author_id

    def _render_status(self) -> None:
        self._avatar.setPixmap(make_avatar(self._author_initials, 38, status=self._status))
        tip = status_tooltip(self._status, self._author_name)
        self._avatar.setToolTip(tip)
        if self._header is not None:
            self._header.setToolTip(tip)

    def set_status(self, status: UserStatus) -> None:
        if status == self._status:
            return
        self._status = status
        self._render_status()

    def _show_menu(self, pos) -> None:
        if not (self._can_edit or self._can_delete):
            return
        menu = QMenu(self)
        if self._can_edit:
            menu.addAction("Edit", lambda: self.edit_requested.emit(self.message.id))
        if self._can_delete:
            menu.addAction("Delete", lambda: self.delete_requested.emit(self.message.id))
        menu.exec(self.mapToGlobal(pos))


def _escape(text: str) -> str:
    return (
        text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("\n", "<br>")
    )


class MessageListView(QScrollArea):
    """Vertical list of message rows with de-duplication and auto-scroll."""

    edit_requested = Signal(int)
    delete_requested = Signal(int)
    download_requested = Signal(int)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._current_user_id = 0
        self._is_admin = False
        self._ids: set[int] = set()
        self._widgets: dict[int, MessageWidget] = {}
        self._presence: dict[int, UserStatus] = {}

        self._container = QWidget()
        self._layout = QVBoxLayout(self._container)
        self._layout.setContentsMargins(6, 6, 6, 6)
        self._layout.setSpacing(2)
        self._layout.addStretch(1)
        self.setWidget(self._container)

    def configure(self, current_user_id: int, is_admin: bool) -> None:
        self._current_user_id = current_user_id
        self._is_admin = is_admin

    def clear(self) -> None:
        self._ids.clear()
        self._widgets.clear()
        while self._layout.count() > 1:  # keep the trailing stretch
            item = self._layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

    def set_messages(self, messages: list[Message]) -> None:
        self.clear()
        self.append_messages(messages)

    def append_messages(self, messages: list[Message]) -> None:
        added = False
        for message in messages:
            if message.id in self._ids:
                continue
            self._ids.add(message.id)
            widget = self._make_widget(message)
            self._layout.insertWidget(self._layout.count() - 1, widget)
            added = True
        if added:
            QTimer.singleShot(0, self._scroll_to_bottom)

    def update_messages(self, messages: list[Message]) -> None:
        """Re-render already-shown rows that were edited or deleted elsewhere.
        Unknown ids are ignored (the new-message path handles brand-new rows)."""
        for message in messages:
            old = self._widgets.get(message.id)
            if old is None:
                continue
            index = self._layout.indexOf(old)
            if index < 0:
                continue
            widget = self._make_widget(message)
            self._layout.insertWidget(index, widget)
            self._layout.removeWidget(old)
            old.deleteLater()

    def apply_presence(self, presence: dict[int, UserStatus]) -> None:
        """Refresh every visible author's avatar dot from the latest presence map."""
        self._presence = presence
        for widget in self._widgets.values():
            status = presence.get(widget.author_id)
            if status is not None:
                widget.set_status(status)

    def _make_widget(self, message: Message) -> "MessageWidget":
        widget = MessageWidget(message, self._current_user_id, self._is_admin)
        # Newly rendered rows should show live presence, not the status captured
        # when the message was fetched.
        live = self._presence.get(message.author_id)
        if live is not None:
            widget.set_status(live)
        widget.edit_requested.connect(self.edit_requested)
        widget.delete_requested.connect(self.delete_requested)
        widget.download_requested.connect(self.download_requested)
        self._widgets[message.id] = widget
        return widget

    def _scroll_to_bottom(self) -> None:
        bar = self.verticalScrollBar()
        bar.setValue(bar.maximum())


class _ComposerEdit(QTextEdit):
    submit = Signal()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() in (Qt.Key_Return, Qt.Key_Enter) and not (event.modifiers() & Qt.ShiftModifier):
            self.submit.emit()
            return
        super().keyPressEvent(event)


class Composer(QFrame):
    """Multiline input + attachment picker. Enter sends, Shift+Enter inserts a newline."""

    send = Signal(str, list)  # body, list[(name, mime, bytes)]

    def __init__(self, max_attachment_mb: int, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("Composer")
        self.max_attachment_mb = max_attachment_mb
        self._pending: list[tuple[str, str, bytes]] = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)

        self._attach_label = QLabel("")
        self._attach_label.setObjectName("Muted")
        self._attach_label.setVisible(False)
        layout.addWidget(self._attach_label)

        self.edit = _ComposerEdit()
        self.edit.setPlaceholderText("Write a message…  (Enter to send, Shift+Enter for a new line)")
        self.edit.setFixedHeight(74)
        self.edit.submit.connect(self._emit_send)
        layout.addWidget(self.edit)

        row = QHBoxLayout()
        attach_btn = QPushButton("📎 Attach")
        attach_btn.clicked.connect(self._pick_files)
        row.addWidget(attach_btn)
        self._clear_btn = QPushButton("Clear files")
        self._clear_btn.setObjectName("Link")
        self._clear_btn.clicked.connect(self._clear_pending)
        self._clear_btn.setVisible(False)
        row.addWidget(self._clear_btn)
        row.addStretch(1)
        send_btn = QPushButton("Send")
        send_btn.setObjectName("Primary")
        send_btn.clicked.connect(self._emit_send)
        row.addWidget(send_btn)
        layout.addLayout(row)

    def set_enabled_state(self, enabled: bool) -> None:
        self.edit.setEnabled(enabled)

    def _pick_files(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(self, "Choose files to attach")
        limit = self.max_attachment_mb * 1024 * 1024
        for path_str in paths:
            path = Path(path_str)
            try:
                data = path.read_bytes()
            except OSError:
                continue
            if len(data) > limit:
                self._attach_label.setText(f"'{path.name}' exceeds {self.max_attachment_mb} MB and was skipped.")
                self._attach_label.setVisible(True)
                continue
            mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
            self._pending.append((path.name, mime, data))
        self._refresh_pending()

    def _clear_pending(self) -> None:
        self._pending.clear()
        self._refresh_pending()

    def _refresh_pending(self) -> None:
        if self._pending:
            names = ", ".join(name for name, _, _ in self._pending)
            self._attach_label.setText(f"Attached: {names}")
            self._attach_label.setVisible(True)
            self._clear_btn.setVisible(True)
        else:
            self._attach_label.setVisible(False)
            self._clear_btn.setVisible(False)

    def _emit_send(self) -> None:
        body = self.edit.toPlainText().strip()
        if not body and not self._pending:
            return
        attachments = list(self._pending)
        self.send.emit(body, attachments)

    def reset(self) -> None:
        self.edit.clear()
        self._clear_pending()
        self.edit.setFocus()
