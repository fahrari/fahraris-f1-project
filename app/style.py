DARK_STYLE = """
QMainWindow, QWidget {
    background-color: #000000;
    color: #F0F0F0;
    font-family: "Coolvetica";
    font-size: 13px;
}

QTabWidget::pane {
    border: 1px solid #1f1f1f;
    border-radius: 8px;
    background: #000000;
}
QTabBar::tab {
    background: #0a0a0a;
    color: #888;
    padding: 8px 20px;
    border: none;
    font-weight: 500;
    font-family: "Edge Racer";
    font-size: 13px;
}
QTabBar::tab:selected {
    background: #E8002D;
    color: white;
}
QTabBar::tab:hover:!selected {
    background: #1a1a1a;
    color: #F0F0F0;
}

QComboBox {
    background: #0a0a0a;
    border: 1px solid #1f1f1f;
    border-radius: 6px;
    padding: 5px 10px;
    color: #F0F0F0;
    min-width: 180px;
}
QComboBox:focus { border-color: #E8002D; }
QComboBox QAbstractItemView {
    background: #0a0a0a;
    color: #F0F0F0;
    selection-background-color: #E8002D;
}
QComboBox::drop-down { border: none; }

QLabel { color: #F0F0F0; }
QLabel#muted { color: #666; font-size: 11px; }
QLabel#header { font-size: 26px; font-weight: 700; font-family: "Edge Racer"; }
QLabel#section { font-size: 15px; font-weight: 600; margin-top: 10px; font-family: "Edge Racer"; }
QLabel#champion { font-size: 18px; font-weight: 700; color: #FFD700; }

QPushButton {
    background: #E8002D;
    color: white;
    border: none;
    border-radius: 6px;
    padding: 7px 18px;
    font-weight: 600;
}
QPushButton:hover { background: #c40026; }
QPushButton:disabled { background: #222; color: #555; }
QPushButton#secondary {
    background: #0a0a0a;
    color: #F0F0F0;
    border: 1px solid #1f1f1f;
}
QPushButton#secondary:hover { background: #1a1a1a; }

QTableWidget {
    background: #0a0a0a;
    border: 1px solid #1f1f1f;
    border-radius: 8px;
    gridline-color: #1a1a1a;
    color: #F0F0F0;
}
QTableWidget::item { padding: 6px 10px; }
QTableWidget::item:selected { background: #E8002D33; color: #F0F0F0; }
QHeaderView::section {
    background: #000000;
    color: #666;
    padding: 6px 10px;
    border: none;
    border-bottom: 1px solid #1f1f1f;
    font-size: 11px;
    text-transform: uppercase;
    font-weight: 600;
}

QScrollBar:vertical {
    background: #0a0a0a; width: 6px; border-radius: 3px;
}
QScrollBar::handle:vertical { background: #333; border-radius: 3px; min-height: 30px; }
QScrollBar::handle:vertical:hover { background: #E8002D; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar:horizontal {
    background: #0a0a0a; height: 6px; border-radius: 3px;
}
QScrollBar::handle:horizontal { background: #333; border-radius: 3px; min-width: 30px; }
QScrollBar::handle:horizontal:hover { background: #E8002D; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; }

QProgressBar {
    background: #0a0a0a; border-radius: 4px;
    text-align: center; color: white; font-size: 11px;
}
QProgressBar::chunk { background: #E8002D; border-radius: 4px; }

QSplitter::handle { background: #1a1a1a; }
"""
