"""QComboBox with animated hover highlight on items."""
from PyQt6.QtWidgets import QComboBox, QStyledItemDelegate, QStyle
from PyQt6.QtCore import Qt, QSize, QTimer, QRect
from PyQt6.QtGui import QPainter, QColor, QFont, QPen


class HoverDelegate(QStyledItemDelegate):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._hovered = -1
        self._scales: dict[int, float] = {}
        self._timers: dict[int, QTimer] = {}

    def set_hovered(self, row: int):
        prev = self._hovered
        self._hovered = row
        if prev != row:
            self._animate(prev, entering=False)
        if row >= 0:
            self._animate(row, entering=True)

    def _animate(self, row: int, entering: bool):
        if row < 0:
            return
        if row in self._timers:
            self._timers[row].stop()
        end = 1.0 if entering else 0.0
        delta = 0.1 if entering else -0.1

        def tick():
            cur = self._scales.get(row, 0.0)
            nxt = max(0.0, min(1.0, cur + delta))
            self._scales[row] = nxt
            view = self.parent()
            if view and hasattr(view, 'viewport'):
                view.viewport().update()
            if abs(nxt - end) < 0.01:
                self._scales[row] = end
                self._timers[row].stop()

        t = QTimer(self)
        t.setInterval(16)
        t.timeout.connect(tick)
        self._timers[row] = t
        t.start()

    def sizeHint(self, option, index) -> QSize:
        # Fixed height — never changes, avoids the red-box resize artifact
        return QSize(super().sizeHint(option, index).width(), 42)

    def paint(self, painter: QPainter, option, index):
        painter.save()
        row = index.row()
        scale = self._scales.get(row, 0.0)
        is_selected = bool(option.state & QStyle.StateFlag.State_Selected)
        rect: QRect = option.rect

        # Background — soft tint only, never a solid fill
        if is_selected:
            painter.fillRect(rect, QColor(232, 0, 45, 60))
        elif scale > 0.01:
            painter.fillRect(rect, QColor(232, 0, 45, int(scale * 30)))

        # Left accent bar — selected is fully opaque, hover fades in
        bar_alpha = 255 if is_selected else int(scale * 200)
        if bar_alpha > 0:
            painter.fillRect(rect.left(), rect.top() + 5, 3, rect.height() - 10,
                             QColor(232, 0, 45, bar_alpha))

        # Text
        font = QFont(option.font)
        if is_selected or scale > 0.5:
            font.setWeight(QFont.Weight.Medium)
        painter.setFont(font)

        brightness = int(200 + scale * 55)
        text_color = QColor(255, 255, 255) if is_selected else QColor(brightness, brightness, brightness)
        painter.setPen(QPen(text_color))
        painter.drawText(rect.adjusted(16, 0, -8, 0), Qt.AlignmentFlag.AlignVCenter, index.data())

        painter.restore()


class HoverComboBox(QComboBox):
    """QComboBox whose dropdown items animate on hover."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._delegate = HoverDelegate(self.view())
        self.view().setItemDelegate(self._delegate)
        self.view().viewport().setMouseTracking(True)
        self.view().viewport().installEventFilter(self)
        self.setStyleSheet("""
            QComboBox {
                background: #0a0a0a;
                color: #F0F0F0;
                border: 1px solid #2a2a2a;
                border-radius: 6px;
                padding: 6px 32px 6px 12px;
                font-size: 13px;
            }
            QComboBox:hover { border-color: #E8002D; }
            QComboBox::drop-down { border: none; width: 24px; }
            QComboBox::down-arrow {
                image: none;
                border-left: 4px solid transparent;
                border-right: 4px solid transparent;
                border-top: 6px solid #888;
                width: 0; height: 0;
            }
            QComboBox QAbstractItemView {
                background: #0a0a0a;
                border: 1px solid #2a2a2a;
                border-radius: 8px;
                outline: none;
                padding: 4px 0;
                selection-background-color: transparent;
            }
            QComboBox QAbstractItemView::item {
                min-height: 42px;
                padding-left: 16px;
                background: transparent;
            }
            QComboBox QAbstractItemView::item:selected {
                background: transparent;
            }
        """)

    def showPopup(self):
        super().showPopup()
        from PyQt6.QtWidgets import QFrame
        popup = self.findChild(QFrame)
        if popup:
            item_h = 42
            max_h = item_h * 5 + 12  # 5 items + padding
            popup.setMaximumHeight(max_h)
            # Always position below the combo box
            pos = self.mapToGlobal(self.rect().bottomLeft())
            popup.move(pos)

    def eventFilter(self, obj, event):
        from PyQt6.QtCore import QEvent
        if obj is self.view().viewport():
            if event.type() == QEvent.Type.MouseMove:
                index = self.view().indexAt(event.pos())
                self._delegate.set_hovered(index.row() if index.isValid() else -1)
            elif event.type() == QEvent.Type.Leave:
                self._delegate.set_hovered(-1)
        return super().eventFilter(obj, event)
