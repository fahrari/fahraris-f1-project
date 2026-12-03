from PyQt6.QtWidgets import QLabel
from PyQt6.QtCore import QTimer


class TypewriterLabel(QLabel):
    """QLabel that reveals text one character at a time."""

    def __init__(self, text="", interval=35, parent=None):
        super().__init__(parent)
        self._full_text = text
        self._interval = interval
        self._pos = 0
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        if text:
            self.setText(text)

    def set_text(self, text: str, play: bool = True):
        """Set new text and optionally start the animation."""
        self._timer.stop()
        self._full_text = text
        self._pos = 0
        super().setText("")
        if play:
            self._timer.start(self._interval)
        else:
            super().setText(text)

    def play(self):
        self._pos = 0
        super().setText("")
        self._timer.start(self._interval)

    def _tick(self):
        self._pos += 1
        super().setText(self._full_text[: self._pos])
        if self._pos >= len(self._full_text):
            self._timer.stop()
