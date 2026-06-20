"""Modal dialogs: user picker, workspace members, admin personnel, profile."""
from __future__ import annotations

from typing import Callable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..domain.enums import Role
from ..domain.models import User
from ..services.container import Services
from .helpers import confirm, show_error, status_tooltip


class UserPickerDialog(QDialog):
    """Search a set of users and pick one. ``provider(query)`` returns candidates."""

    def __init__(
        self, provider: Callable[[str], list[User]], title: str, parent=None, show_initial: bool = False
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setMinimumSize(420, 460)
        self.provider = provider
        self.selected: User | None = None
        self._results: list[User] = []

        layout = QVBoxLayout(self)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Type a name or e-mail…")
        self.search.textChanged.connect(self._refresh)
        layout.addWidget(self.search)

        self.list = QListWidget()
        self.list.itemDoubleClicked.connect(lambda _: self._accept())
        layout.addWidget(self.list)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        cancel = QPushButton("Cancel")
        cancel.clicked.connect(self.reject)
        ok = QPushButton("Select")
        ok.setObjectName("Primary")
        ok.clicked.connect(self._accept)
        buttons.addWidget(cancel)
        buttons.addWidget(ok)
        layout.addLayout(buttons)

        if show_initial:
            self._refresh("")

    def _refresh(self, text: str) -> None:
        self.list.clear()
        try:
            self._results = self.provider(text.strip())
        except Exception as exc:
            show_error(self, exc)
            self._results = []
        for user in self._results:
            item = QListWidgetItem(f"{user.full_name}  ·  {user.email}")
            item.setData(Qt.UserRole, user)
            item.setToolTip(status_tooltip(user.status, user.full_name))
            self.list.addItem(item)

    def _accept(self) -> None:
        item = self.list.currentItem()
        if item is None:
            return
        self.selected = item.data(Qt.UserRole)
        self.accept()


class MembersDialog(QDialog):
    """List workspace members; owner/admin can add and remove."""

    def __init__(self, services: Services, actor: User, workspace, parent=None) -> None:
        super().__init__(parent)
        self.services = services
        self.actor = actor
        self.workspace = workspace
        self.can_manage = services.workspaces.can_manage(actor, workspace)
        self.setWindowTitle(f"Members — {workspace.name}")
        self.setMinimumSize(440, 480)

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(f"Members of '{workspace.name}'"))
        self.list = QListWidget()
        layout.addWidget(self.list)

        buttons = QHBoxLayout()
        if self.can_manage:
            add = QPushButton("Add member")
            add.setObjectName("Primary")
            add.clicked.connect(self._add)
            remove = QPushButton("Remove")
            remove.setObjectName("Danger")
            remove.clicked.connect(self._remove)
            buttons.addWidget(add)
            buttons.addWidget(remove)
        buttons.addStretch(1)
        close = QPushButton("Close")
        close.clicked.connect(self.accept)
        buttons.addWidget(close)
        layout.addLayout(buttons)

        self._reload()

    def _reload(self) -> None:
        self.list.clear()
        for user in self.services.workspaces.list_members(self.actor, self.workspace.id):
            suffix = "  (owner)" if user.id == self.workspace.created_by_id else ""
            item = QListWidgetItem(f"{user.full_name}  ·  {user.email}{suffix}")
            item.setData(Qt.UserRole, user)
            item.setToolTip(status_tooltip(user.status, user.full_name))
            self.list.addItem(item)

    def _add(self) -> None:
        existing = {u.id for u in self.services.workspaces.list_members(self.actor, self.workspace.id)}

        def provider(query: str) -> list[User]:
            return [u for u in self.services.users.search(query) if u.id not in existing]

        picker = UserPickerDialog(provider, "Add a member", self)
        if picker.exec() == QDialog.Accepted and picker.selected:
            try:
                self.services.workspaces.add_member(self.actor, self.workspace.id, picker.selected.id)
                self._reload()
            except Exception as exc:
                show_error(self, exc)

    def _remove(self) -> None:
        item = self.list.currentItem()
        if item is None:
            return
        user: User = item.data(Qt.UserRole)
        if not confirm(self, f"Remove {user.full_name} from this workspace?"):
            return
        try:
            self.services.workspaces.remove_member(self.actor, self.workspace.id, user.id)
            self._reload()
        except Exception as exc:
            show_error(self, exc)


class UserEditDialog(QDialog):
    """Create or edit an account (admin personnel module)."""

    def __init__(self, parent=None, user: User | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Edit user" if user else "New user")
        self.setMinimumWidth(380)
        self.result_data: dict | None = None

        layout = QVBoxLayout(self)
        self.name = QLineEdit(user.name if user else "")
        self.name.setPlaceholderText("First name")
        self.surname = QLineEdit(user.surname if user else "")
        self.surname.setPlaceholderText("Surname")
        self.email = QLineEdit(user.email if user else "")
        self.email.setPlaceholderText("E-mail")
        self.role = QComboBox()
        for role in (Role.USER, Role.ADMIN):
            self.role.addItem(role.label, role)
        if user:
            self.role.setCurrentIndex(1 if user.role == Role.ADMIN else 0)
        self.password = QLineEdit()
        self.password.setEchoMode(QLineEdit.Password)
        self.password.setPlaceholderText(
            "Password (leave blank to keep)" if user else "Password (min 6 characters)"
        )
        for w in (
            QLabel("First name"), self.name,
            QLabel("Surname"), self.surname,
            QLabel("E-mail"), self.email,
            QLabel("Role"), self.role,
            QLabel("Password"), self.password,
        ):
            layout.addWidget(w)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        cancel = QPushButton("Cancel")
        cancel.clicked.connect(self.reject)
        save = QPushButton("Save")
        save.setObjectName("Primary")
        save.clicked.connect(self._accept)
        buttons.addWidget(cancel)
        buttons.addWidget(save)
        layout.addLayout(buttons)

    def _accept(self) -> None:
        self.result_data = {
            "name": self.name.text(),
            "surname": self.surname.text(),
            "email": self.email.text(),
            "role": self.role.currentData(),
            "password": self.password.text(),
        }
        self.accept()


class AdminUsersDialog(QDialog):
    """Administrator-only panel to manage all accounts."""

    def __init__(self, services: Services, actor: User, parent=None) -> None:
        super().__init__(parent)
        self.services = services
        self.actor = actor
        self.setWindowTitle("Personnel management")
        self.setMinimumSize(720, 480)
        self._users: list[User] = []

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("All accounts"))

        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["First name", "Surname", "E-mail", "Role", "Status"])
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        layout.addWidget(self.table)

        buttons = QHBoxLayout()
        for label, slot, name in (
            ("Add user", self._add, "Primary"),
            ("Edit", self._edit, ""),
            ("Reset password", self._reset, ""),
            ("Delete", self._delete, "Danger"),
        ):
            btn = QPushButton(label)
            if name:
                btn.setObjectName(name)
            btn.clicked.connect(slot)
            buttons.addWidget(btn)
        buttons.addStretch(1)
        close = QPushButton("Close")
        close.clicked.connect(self.accept)
        buttons.addWidget(close)
        layout.addLayout(buttons)

        self._reload()

    def _reload(self) -> None:
        try:
            self._users = self.services.users.list_users(self.actor)
        except Exception as exc:
            show_error(self, exc)
            return
        self.table.setRowCount(len(self._users))
        for row, user in enumerate(self._users):
            values = [user.name, user.surname, user.email, user.role.label, user.status.label]
            for col, value in enumerate(values):
                self.table.setItem(row, col, QTableWidgetItem(value))

    def _current_user(self) -> User | None:
        row = self.table.currentRow()
        if 0 <= row < len(self._users):
            return self._users[row]
        return None

    def _add(self) -> None:
        dialog = UserEditDialog(self)
        if dialog.exec() != QDialog.Accepted or dialog.result_data is None:
            return
        data = dialog.result_data
        try:
            self.services.users.create_user(
                self.actor, data["name"], data["surname"], data["email"], data["password"], data["role"]
            )
            self._reload()
        except Exception as exc:
            show_error(self, exc)

    def _edit(self) -> None:
        user = self._current_user()
        if user is None:
            return
        dialog = UserEditDialog(self, user=user)
        if dialog.exec() != QDialog.Accepted or dialog.result_data is None:
            return
        data = dialog.result_data
        try:
            self.services.users.update_user(
                self.actor, user.id, data["name"], data["surname"], data["email"], data["role"]
            )
            if data["password"]:
                self.services.users.reset_password(self.actor, user.id, data["password"])
            self._reload()
        except Exception as exc:
            show_error(self, exc)

    def _reset(self) -> None:
        user = self._current_user()
        if user is None:
            return
        from PySide6.QtWidgets import QInputDialog

        new_password, ok = QInputDialog.getText(
            self, "Reset password", f"New password for {user.full_name}:", QLineEdit.Password
        )
        if not ok:
            return
        try:
            self.services.users.reset_password(self.actor, user.id, new_password)
            QMessageBox.information(self, "Komunikator", "Password updated.")
        except Exception as exc:
            show_error(self, exc)

    def _delete(self) -> None:
        user = self._current_user()
        if user is None:
            return
        if not confirm(self, f"Delete {user.full_name} ({user.email})? This cannot be undone."):
            return
        try:
            self.services.users.delete_user(self.actor, user.id)
            self._reload()
        except Exception as exc:
            show_error(self, exc)


class ProfileDialog(QDialog):
    """Edit own profile and change own password."""

    def __init__(self, services: Services, actor: User, parent=None) -> None:
        super().__init__(parent)
        self.services = services
        self.actor = actor
        self.updated_user: User | None = None
        self.setWindowTitle("My profile")
        self.setMinimumWidth(380)

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Profile"))
        self.name = QLineEdit(actor.name)
        self.surname = QLineEdit(actor.surname)
        layout.addWidget(QLabel("First name"))
        layout.addWidget(self.name)
        layout.addWidget(QLabel("Surname"))
        layout.addWidget(self.surname)
        save_profile = QPushButton("Save profile")
        save_profile.setObjectName("Primary")
        save_profile.clicked.connect(self._save_profile)
        layout.addWidget(save_profile)

        line = QWidget()
        line.setFixedHeight(1)
        line.setStyleSheet("background:#34353c;")
        layout.addWidget(line)

        layout.addWidget(QLabel("Change password"))
        self.old_pw = QLineEdit()
        self.old_pw.setEchoMode(QLineEdit.Password)
        self.old_pw.setPlaceholderText("Current password")
        self.new_pw = QLineEdit()
        self.new_pw.setEchoMode(QLineEdit.Password)
        self.new_pw.setPlaceholderText("New password")
        self.confirm_pw = QLineEdit()
        self.confirm_pw.setEchoMode(QLineEdit.Password)
        self.confirm_pw.setPlaceholderText("Confirm new password")
        for w in (self.old_pw, self.new_pw, self.confirm_pw):
            layout.addWidget(w)
        change_pw = QPushButton("Change password")
        change_pw.clicked.connect(self._change_password)
        layout.addWidget(change_pw)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        close = QPushButton("Close")
        close.clicked.connect(self.accept)
        buttons.addWidget(close)
        layout.addLayout(buttons)

    def _save_profile(self) -> None:
        try:
            self.updated_user = self.services.users.update_own_profile(
                self.actor, self.name.text(), self.surname.text()
            )
            QMessageBox.information(self, "Komunikator", "Profile updated.")
        except Exception as exc:
            show_error(self, exc)

    def _change_password(self) -> None:
        if self.new_pw.text() != self.confirm_pw.text():
            show_error(self, ValueError("New passwords do not match."))
            return
        try:
            self.services.users.change_own_password(self.actor, self.old_pw.text(), self.new_pw.text())
            for w in (self.old_pw, self.new_pw, self.confirm_pw):
                w.clear()
            QMessageBox.information(self, "Komunikator", "Password changed.")
        except Exception as exc:
            show_error(self, exc)
