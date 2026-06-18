"""First-run dialog asking for the PostgreSQL connection string.

Shown only when no DATABASE_URL is configured (no env var / `.env` / saved file).
On success the string is persisted to the per-user config so the executable
remembers it next time.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
)

from ..config import save_database_url
from ..db.connection import try_connect


class ConnectDialog(QDialog):
    def __init__(self, current: str = "", parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Connect to database")
        self.setMinimumWidth(560)
        self.dsn = ""

        layout = QVBoxLayout(self)
        title = QLabel("Database connection")
        title.setObjectName("H2")
        layout.addWidget(title)

        hint = QLabel(
            "Paste your PostgreSQL connection string. For a free Neon database see "
            "SETUP_DATABASE.md. It looks like:\n"
            "postgresql://user:password@host/dbname?sslmode=require"
        )
        hint.setObjectName("Muted")
        hint.setWordWrap(True)
        layout.addWidget(hint)

        self.input = QLineEdit(current)
        self.input.setPlaceholderText("postgresql://user:password@host/dbname?sslmode=require")
        layout.addWidget(self.input)

        self.status = QLabel("")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)

        buttons = QHBoxLayout()
        test_btn = QPushButton("Test connection")
        test_btn.clicked.connect(self._on_test)
        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        save_btn = QPushButton("Save && continue")
        save_btn.setObjectName("Primary")
        save_btn.setDefault(True)
        save_btn.clicked.connect(self._on_save)
        buttons.addWidget(test_btn)
        buttons.addStretch(1)
        buttons.addWidget(cancel_btn)
        buttons.addWidget(save_btn)
        layout.addLayout(buttons)

    def _current(self) -> str:
        return self.input.text().strip()

    def _on_test(self) -> None:
        dsn = self._current()
        if not dsn:
            self.status.setText("Please enter a connection string first.")
            return
        self.status.setText("Connecting…")
        self.setCursor(Qt.WaitCursor)
        ok, error = try_connect(dsn)
        self.unsetCursor()
        self.status.setText("✓ Connection successful." if ok else f"✗ {error}")

    def _on_save(self) -> None:
        dsn = self._current()
        if not dsn:
            self.status.setText("Please enter a connection string first.")
            return
        ok, error = try_connect(dsn)
        if not ok:
            self.status.setText(f"✗ Could not connect: {error}")
            return
        save_database_url(dsn)
        self.dsn = dsn
        self.accept()
