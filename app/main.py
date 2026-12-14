from __future__ import annotations

import sys

from PySide6.QtGui import QColor, QFont, QPalette
from PySide6.QtWidgets import QApplication, QDialog

from .database import initialize_database
from .services import has_users
from .ui import APP_STYLE, LoginDialog, MainWindow, SetupDialog


def main() -> int:
    initialize_database()
    app = QApplication(sys.argv)
    app.setApplicationName("Kasir Desktop")
    app.setOrganizationName("Kasir Desktop")
    app.setStyle("Fusion")
    app.setFont(QFont("Segoe UI", 10))
    palette = app.palette()
    palette.setColor(QPalette.ColorRole.PlaceholderText, QColor("#6B6B6B"))
    app.setPalette(palette)
    app.setStyleSheet(APP_STYLE)

    if not has_users():
        setup = SetupDialog()
        if setup.exec() != QDialog.DialogCode.Accepted:
            return 0

    login = LoginDialog()
    if login.exec() != QDialog.DialogCode.Accepted or not login.user:
        return 0
    window = MainWindow(login.user)
    app.main_window = window
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())

