"""Application-wide Qt Style Sheet (dark, Slack-ish)."""

STYLESHEET = """
* { font-family: "Segoe UI", "Noto Sans", sans-serif; font-size: 13px; color: #e8e8ea; }
QWidget { background: #1c1d22; }
QMainWindow, QDialog { background: #1c1d22; }

QLabel#H1 { font-size: 22px; font-weight: 700; }
QLabel#H2 { font-size: 16px; font-weight: 600; }
QLabel#Muted { color: #9aa0aa; }
QLabel#Error { color: #e06c75; }

QFrame#Card { background: #25262c; border: 1px solid #34353c; border-radius: 10px; }
QFrame#Sidebar { background: #202128; border-right: 1px solid #34353c; }
QFrame#WorkspaceBar { background: #15161a; border-right: 1px solid #34353c; }
QFrame#TopBar { background: #202128; border-bottom: 1px solid #34353c; }
QFrame#Composer { background: #25262c; border: 1px solid #34353c; border-radius: 10px; }
QFrame#MessageRow { background: transparent; }
QFrame#MessageRow:hover { background: #232429; border-radius: 6px; }

QLineEdit, QTextEdit, QComboBox {
    background: #2b2c33; border: 1px solid #3a3b43; border-radius: 8px; padding: 7px 9px;
    selection-background-color: #4f6bed;
}
QLineEdit:focus, QTextEdit:focus, QComboBox:focus { border: 1px solid #4f6bed; }

QPushButton {
    background: #2f3038; border: 1px solid #3a3b43; border-radius: 8px; padding: 7px 14px;
}
QPushButton:hover { background: #393a43; }
QPushButton:pressed { background: #2a2b32; }
QPushButton#Primary { background: #4f6bed; border: none; font-weight: 600; }
QPushButton#Primary:hover { background: #5d77f0; }
QPushButton#Danger { background: #b1402f; border: none; }
QPushButton#Danger:hover { background: #c64a37; }
QPushButton#Link { background: transparent; border: none; color: #7e96f5; padding: 2px; }
QPushButton#Ghost { background: transparent; border: none; text-align: left; padding: 6px 10px; }
QPushButton#Ghost:hover { background: #2c2d34; border-radius: 6px; }
QPushButton#Ghost:checked { background: #36406e; border-radius: 6px; }

QListWidget { background: transparent; border: none; }
QListWidget::item { padding: 6px 10px; border-radius: 6px; }
QListWidget::item:selected { background: #36406e; }
QListWidget::item:hover { background: #2c2d34; }

QTableWidget { background: #25262c; gridline-color: #34353c; border: 1px solid #34353c; border-radius: 8px; }
QHeaderView::section { background: #2b2c33; padding: 6px; border: none; }

QScrollBar:vertical { background: transparent; width: 10px; margin: 2px; }
QScrollBar::handle:vertical { background: #3a3b43; border-radius: 5px; min-height: 24px; }
QScrollBar::add-line, QScrollBar::sub-line { height: 0; }

QLabel#Badge { background: #c0392b; color: white; border-radius: 9px; padding: 1px 6px; font-size: 11px; font-weight: 700; }
QLabel#WsButton { color: white; border-radius: 10px; font-weight: 700; }
"""
