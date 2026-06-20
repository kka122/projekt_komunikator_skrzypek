"""Small, reusable UI helpers: avatars, formatting, message boxes."""
from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import Qt
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPixmap
from PySide6.QtWidgets import QMessageBox, QWidget

from ..domain.enums import UserStatus
from ..domain.errors import AppError

_PALETTE = [
    "#4f6bed", "#2bac76", "#d9a441", "#c0506b",
    "#8e5bd9", "#3aa6b9", "#d97742", "#5a7d2a",
]


def color_for(text: str) -> str:
    key = text or "?"
    return _PALETTE[sum(ord(c) for c in key) % len(_PALETTE)]


def make_avatar(
    initials: str,
    diameter: int = 36,
    color: str | None = None,
    status: "UserStatus | None" = None,
) -> QPixmap:
    color = color or color_for(initials)
    pix = QPixmap(diameter, diameter)
    pix.fill(Qt.transparent)
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setBrush(QBrush(QColor(color)))
    painter.setPen(Qt.NoPen)
    painter.drawEllipse(0, 0, diameter, diameter)
    painter.setPen(QColor("#ffffff"))
    font = QFont()
    font.setBold(True)
    font.setPixelSize(int(diameter * 0.4))
    painter.setFont(font)
    painter.drawText(pix.rect(), Qt.AlignCenter, (initials or "?")[:2])
    if status is not None:
        # Presence dot in the bottom-right corner, with a dark ring so it reads
        # clearly against any avatar colour.
        dot = max(8, int(diameter * 0.30))
        ring = dot + 4
        rx = diameter - ring
        ry = diameter - ring
        painter.setBrush(QColor("#1e1f24"))
        painter.setPen(Qt.NoPen)
        painter.drawEllipse(rx, ry, ring, ring)
        painter.setBrush(QColor(status.dot_color))
        painter.drawEllipse(rx + 2, ry + 2, dot, dot)
    painter.end()
    return pix


def status_dot(status: UserStatus, diameter: int = 12) -> QPixmap:
    """A standalone coloured presence dot (e.g. as a list-item icon)."""
    pix = QPixmap(diameter, diameter)
    pix.fill(Qt.transparent)
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor(status.dot_color))
    painter.drawEllipse(1, 1, diameter - 2, diameter - 2)
    painter.end()
    return pix


def status_tooltip(status: UserStatus, name: str | None = None) -> str:
    """Rich-text tooltip showing a coloured presence dot and the status label.

    Used wherever a user's profile (avatar / name / list row) is shown so that
    hovering reveals their current activity status.
    """
    dot = f"<span style='color:{status.dot_color};'>●</span>"
    line = f"{dot} {status.label}"
    if name:
        return f"<b>{name}</b><br>{line}"
    return line


def human_size(num_bytes: int) -> str:
    size = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return f"{size:.0f} {unit}" if unit == "B" else f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} GB"


def format_time(dt: datetime | None) -> str:
    if dt is None:
        return ""
    local = dt.astimezone() if dt.tzinfo else dt
    if local.date() == datetime.now().date():
        return local.strftime("%H:%M")
    return local.strftime("%Y-%m-%d %H:%M")


def show_error(parent: QWidget | None, exc: Exception) -> None:
    text = str(exc) if isinstance(exc, AppError) else f"Unexpected error:\n{exc}"
    QMessageBox.warning(parent, "Komunikator", text)


def confirm(parent: QWidget | None, text: str, title: str = "Please confirm") -> bool:
    reply = QMessageBox.question(
        parent, title, text, QMessageBox.Yes | QMessageBox.No, QMessageBox.No
    )
    return reply == QMessageBox.Yes
