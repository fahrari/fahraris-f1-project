"""Reusable matplotlib canvas widget with scroll-triggered bar animation."""
import os
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from matplotlib import font_manager, rcParams
from PyQt6.QtCore import QTimer, QEvent
from PyQt6.QtWidgets import QScrollArea

_font_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
                          "coolvetica", "Coolvetica Rg.otf")
if os.path.exists(_font_path):
    font_manager.fontManager.addfont(_font_path)
    rcParams["font.family"] = "Coolvetica"


def _ease_out_cubic(t: float) -> float:
    return 1 - (1 - t) ** 3


class ChartCanvas(FigureCanvasQTAgg):
    FRAMES = 20
    INTERVAL = 25  # ms (~40 fps) — lighter on the render thread

    def __init__(self, width=6, height=5, dpi=110):
        self.fig = Figure(figsize=(width, height), dpi=dpi, facecolor="#000000")
        super().__init__(self.fig)
        self.ax = self.fig.add_subplot(111)
        self.setFocusPolicy(self.focusPolicy())  # keep existing
        self.installEventFilter(self)
        self._style_ax()
        self._anim_data = None
        self._frame = 0
        self._played = False
        self._timer = QTimer()
        self._timer.setInterval(self.INTERVAL)
        self._timer.timeout.connect(self._tick)

    def eventFilter(self, obj, event):
        if obj is self and event.type() == QEvent.Type.Wheel:
            # Find parent QScrollArea and forward the wheel event
            parent = self.parent()
            while parent:
                if isinstance(parent, QScrollArea):
                    parent.wheelEvent(event)
                    return True
                parent = parent.parent()
        return super().eventFilter(obj, event)

    def _style_ax(self):
        self.ax.set_facecolor("#000000")
        self.ax.tick_params(colors="#ffffff", labelsize=11)
        self.ax.spines[:].set_color("#222222")
        for spine in self.ax.spines.values():
            spine.set_edgecolor("#222222")
        self.ax.xaxis.label.set_color("#ffffff")
        self.ax.yaxis.label.set_color("#ffffff")

    def set_height(self, inches: float):
        """Resize the figure height and update the widget's minimum height."""
        self.fig.set_figheight(inches)
        px = int(inches * self.fig.dpi)
        self.setMinimumHeight(px)
        self.setMaximumHeight(px)

    def clear(self):
        self._timer.stop()
        self._anim_data = None
        self._frame = 0
        self._played = False
        self.ax.clear()
        self._style_ax()
        self.draw()

    def animate_barh(self, names, values, colors, xlabel="Points"):
        """Store data and draw bars at zero length, waiting for trigger()."""
        self._timer.stop()
        self._anim_data = (names, list(values), colors, xlabel)
        self._frame = 0
        self._played = False
        self._draw_frame(0.0)

    def trigger(self):
        """Call when chart scrolls into view — starts the fly-in."""
        if self._anim_data and not self._played:
            self._played = True
            self._frame = 0
            self._timer.start()

    def _tick(self):
        self._frame += 1
        t = _ease_out_cubic(self._frame / self.FRAMES)
        self._draw_frame(t)
        if self._frame >= self.FRAMES:
            self._timer.stop()
            self._draw_frame(1.0)

    def _draw_frame(self, t: float):
        if not self._anim_data:
            return
        names, values, colors, xlabel = self._anim_data
        self.ax.clear()
        self._style_ax()
        self.ax.barh(names, [v * t for v in values], color=colors, height=0.5)
        self.ax.set_xlim(0, max(values) * 1.08 if values else 1)
        self.ax.set_xlabel(xlabel, color="#ffffff", fontsize=12)
        self.ax.invert_yaxis()
        self.ax.set_ylim(len(names) - 0.5, -0.5)
        self.ax.tick_params(axis="y", labelsize=11, colors="#ffffff", pad=8)
        self.ax.tick_params(axis="x", labelsize=11, colors="#ffffff")
        self.fig.tight_layout(pad=1.5)
        self.fig.canvas.draw_idle()
