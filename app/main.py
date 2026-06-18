from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication, QDialog, QMessageBox

from .config import get_settings
from .db.bootstrap import bootstrap
from .db.connection import Database
from .realtime.events import EventBus
from .realtime.poller import MessagePoller
from .services.container import Services
from .ui.auth_window import AuthWindow
from .ui.connect_dialog import ConnectDialog
from .ui.main_window import MainWindow
from .ui.qss import STYLESHEET


class AppController:
    def __init__(self, app: QApplication) -> None:
        self.app = app
        self.services: Services | None = None
        self.bus: EventBus | None = None
        self.poller: MessagePoller | None = None
        self.relay = None
        self.auth: AuthWindow | None = None
        self.main: MainWindow | None = None

    def _ensure_database(self) -> Database | None:
        settings = get_settings(reload=True)
        dsn = settings.database_url
        while True:
            if dsn:
                try:
                    Database.reset()
                    db = Database.initialize(dsn)
                    bootstrap(db, settings)
                    return db
                except Exception as exc:
                    QMessageBox.critical(
                        None, "Komunikator", f"Could not connect to the database:\n\n{exc}"
                    )
                    dsn = ""  # fall through to the connection dialog
            dialog = ConnectDialog(current=settings.database_url)
            if dialog.exec() != QDialog.Accepted:
                return None
            dsn = dialog.dsn  # already tested by the dialog

    def run(self) -> int:
        self.app.setStyleSheet(STYLESHEET)
        db = self._ensure_database()
        if db is None:
            return 0

        self.services = Services(db)
        self.bus = EventBus()
        self.poller = MessagePoller(self.services, self.bus, self.services.settings.poll_interval)

        from .ui.qt_relay import QtBusRelay

        self.relay = QtBusRelay(self.bus)

        self.auth = AuthWindow(self.services)
        self.auth.authenticated.connect(self._on_authenticated)
        self.auth.show()
        return self.app.exec()

    def _on_authenticated(self, user) -> None:
        self.services.session.sign_in(user)
        self.auth.hide()
        self.main = MainWindow(self.services, self.relay, self.poller)
        self.main.logged_out.connect(self._on_logout)
        self.main.start_session()
        self.main.show()

    def _on_logout(self) -> None:
        if self.main is not None:
            self.main.close()
            self.main = None
        self.services.session.sign_out()
        if self.auth is not None:
            self.auth.reset()
            self.auth.show()


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Komunikator")
    app.setOrganizationName("Politechnika Świętokrzyska")
    controller = AppController(app)
    app._controller = controller
    return controller.run()


if __name__ == "__main__":
    raise SystemExit(main())
