from PyQt6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton
from PyQt6.QtCore import Qt, QTimer, QPropertyAnimation, QEasingCurve
from PyQt6.QtGui import QPixmap, QColor
import os


class WelcomeScreen(QWidget):
    def __init__(self, on_enter):
        super().__init__()
        self._on_enter = on_enter
        self.setWindowTitle("Fahrari's F1 Project")
        self.setMinimumSize(1100, 720)
        self.setStyleSheet("background: #000000;")
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setSpacing(0)

        # F1 logo
        logo_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "f1logo.png")
        logo_label = QLabel()
        logo_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        pixmap = QPixmap(logo_path)
        if not pixmap.isNull():
            import numpy as np
            from PyQt6.QtGui import QImage
            img = pixmap.toImage().convertToFormat(QImage.Format.Format_ARGB32)
            ptr = img.bits()
            ptr.setsize(img.sizeInBytes())
            arr = np.frombuffer(ptr, dtype=np.uint8).reshape((img.height(), img.width(), 4)).copy()
            light = (arr[:, :, 2] > 160) & (arr[:, :, 1] > 160) & (arr[:, :, 0] > 160)
            arr[light, 3] = 0
            result = QImage(arr.tobytes(), img.width(), img.height(), QImage.Format.Format_ARGB32)
            pixmap = QPixmap.fromImage(result)
            logo_label.setPixmap(pixmap.scaledToHeight(80, Qt.TransformationMode.SmoothTransformation))
        layout.addWidget(logo_label)
        layout.addSpacing(32)

        # Title
        title = QLabel("Fahrari's F1 Project")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet("""
            font-family: "Edge Racer Title";
            font-size: 48px;
            font-weight: 800;
            color: #ffffff;
            letter-spacing: 2px;
        """)
        layout.addWidget(title)
        layout.addSpacing(10)

        # Subtitle
        sub = QLabel("Race results · Championship standings · Tyre strategy")
        sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        sub.setStyleSheet("font-family: 'Coolvetica'; font-size: 16px; color: #555;")
        layout.addWidget(sub)
        layout.addSpacing(48)

        # Red divider line
        line = QWidget()
        line.setFixedSize(60, 3)
        line.setStyleSheet("background: #E8002D; border-radius: 2px;")
        layout.addWidget(line, alignment=Qt.AlignmentFlag.AlignCenter)
        layout.addSpacing(48)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(16)

        btn = QPushButton("Enter")
        btn.setFixedSize(160, 46)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.setStyleSheet("""
            QPushButton {
                background: #E8002D;
                color: white;
                border: none;
                border-radius: 8px;
                font-size: 15px;
                font-weight: 700;
                letter-spacing: 1px;
            }
            QPushButton:hover { background: #c40026; }
            QPushButton:pressed { background: #a00020; }
        """)
        btn.clicked.connect(self._enter)
        btn_row.addWidget(btn)

        btn2 = QPushButton("Continue here")
        btn2.setFixedSize(160, 46)
        btn2.setCursor(Qt.CursorShape.PointingHandCursor)
        btn2.setStyleSheet("""
            QPushButton {
                background: transparent;
                color: #ffffff;
                border: 1px solid #333;
                border-radius: 8px;
                font-size: 15px;
                font-weight: 600;
                letter-spacing: 1px;
            }
            QPushButton:hover { border-color: #E8002D; color: #E8002D; }
            QPushButton:pressed { background: #111; }
        """)
        btn2.clicked.connect(self._enter)
        btn_row.addWidget(btn2)

        layout.addLayout(btn_row)

    def _enter(self):
        self._on_enter()
        self.close()
