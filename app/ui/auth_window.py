"""Sign-in / registration window."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ..services.container import Services
from .helpers import show_error


class AuthWindow(QWidget):
    authenticated = Signal(object)  # emits the logged-in User

    def __init__(self, services: Services) -> None:
        super().__init__()
        self.services = services
        self.setWindowTitle("Komunikator — Sign in")
        self.resize(460, 560)

        outer = QVBoxLayout(self)

        card = QFrame()
        card.setObjectName("Card")
        card.setFixedWidth(380)
        # Keep the card at its natural height; don't let it stretch to fill the window.
        card.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Maximum)

        outer.addStretch(1)
        outer.addWidget(card, alignment=Qt.AlignHCenter)
        outer.addStretch(1)

        self.card_layout = QVBoxLayout(card)
        self.card_layout.setContentsMargins(28, 28, 28, 28)
        self.card_layout.setSpacing(10)

        brand = QLabel("Komunikator")
        brand.setObjectName("H1")
        brand.setAlignment(Qt.AlignCenter)
        self.card_layout.addWidget(brand)

        self.stack = QStackedWidget()
        self.card_layout.addWidget(self.stack)
        self.stack.addWidget(self._build_login())
        self.stack.addWidget(self._build_register())

    # ---- login --------------------------------------------------------------
    def _build_login(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setSpacing(8)

        layout.addWidget(QLabel("Sign in to your account"))
        self.login_email = QLineEdit()
        self.login_email.setPlaceholderText("E-mail")
        self.login_password = QLineEdit()
        self.login_password.setPlaceholderText("Password")
        self.login_password.setEchoMode(QLineEdit.Password)
        layout.addWidget(self.login_email)
        layout.addWidget(self.login_password)

        sign_in = QPushButton("Sign in")
        sign_in.setObjectName("Primary")
        sign_in.setDefault(True)
        sign_in.clicked.connect(self._on_login)
        layout.addWidget(sign_in)

        row = QHBoxLayout()
        row.addWidget(QLabel("No account?"))
        to_register = QPushButton("Create one")
        to_register.setObjectName("Link")
        to_register.clicked.connect(lambda: self.stack.setCurrentIndex(1))
        row.addWidget(to_register)
        row.addStretch(1)
        layout.addLayout(row)

        self.login_password.returnPressed.connect(self._on_login)
        self.login_email.returnPressed.connect(lambda: self.login_password.setFocus())
        return page

    # ---- register -----------------------------------------------------------
    def _build_register(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setSpacing(8)

        layout.addWidget(QLabel("Create a new account"))
        self.reg_name = QLineEdit()
        self.reg_name.setPlaceholderText("First name")
        self.reg_surname = QLineEdit()
        self.reg_surname.setPlaceholderText("Surname")
        self.reg_email = QLineEdit()
        self.reg_email.setPlaceholderText("E-mail")
        self.reg_password = QLineEdit()
        self.reg_password.setPlaceholderText("Password (min 6 characters)")
        self.reg_password.setEchoMode(QLineEdit.Password)
        self.reg_confirm = QLineEdit()
        self.reg_confirm.setPlaceholderText("Confirm password")
        self.reg_confirm.setEchoMode(QLineEdit.Password)
        for widget in (self.reg_name, self.reg_surname, self.reg_email, self.reg_password, self.reg_confirm):
            layout.addWidget(widget)

        create = QPushButton("Create account")
        create.setObjectName("Primary")
        create.clicked.connect(self._on_register)
        layout.addWidget(create)

        row = QHBoxLayout()
        row.addWidget(QLabel("Already registered?"))
        to_login = QPushButton("Sign in")
        to_login.setObjectName("Link")
        to_login.clicked.connect(lambda: self.stack.setCurrentIndex(0))
        row.addWidget(to_login)
        row.addStretch(1)
        layout.addLayout(row)

        self.reg_confirm.returnPressed.connect(self._on_register)
        return page

    def reset(self) -> None:
        """Return to a clean login form (used after logout)."""
        self.login_password.clear()
        for field in (self.reg_name, self.reg_surname, self.reg_email, self.reg_password, self.reg_confirm):
            field.clear()
        self.stack.setCurrentIndex(0)
        self.login_email.setFocus()

    # ---- actions ------------------------------------------------------------
    def _on_login(self) -> None:
        try:
            user = self.services.auth.login(self.login_email.text(), self.login_password.text())
        except Exception as exc:
            show_error(self, exc)
            return
        self.authenticated.emit(user)

    def _on_register(self) -> None:
        if self.reg_password.text() != self.reg_confirm.text():
            show_error(self, ValueError("Passwords do not match."))
            return
        try:
            self.services.auth.register(
                self.reg_name.text(),
                self.reg_surname.text(),
                self.reg_email.text(),
                self.reg_password.text(),
            )
            user = self.services.auth.login(self.reg_email.text(), self.reg_password.text())
        except Exception as exc:
            show_error(self, exc)
            return
        self.authenticated.emit(user)
