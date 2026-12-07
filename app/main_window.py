from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QTabWidget, QLabel, QComboBox, QPushButton,
    QDialog, QTextEdit, QProgressBar, QSpinBox,
)
import datetime
from PyQt6.QtCore import Qt, pyqtSignal, QTimer
from PyQt6.QtGui import QFont, QPixmap, QImage, QColor

from app.tabs.race_stats import RaceStatsTab
from app.tabs.strategy import StrategyTab
from app.tabs.academy import AcademyTab
from app.worker import ETLWorker, ErgastWorker
from app.widgets.dino_game import DinoGame
from app.schedule import fetch_schedule
from app.widgets.hover_combo import HoverComboBox


class DownloadDialog(QDialog):
    """Dialog for triggering an ETL pipeline run."""
    data_ready = pyqtSignal(int)  # emitted with the downloaded year when a download succeeds

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Download F1 Data")
        self.setMinimumWidth(480)
        self.worker = None
        self._wait_timer = QTimer(self)
        self._wait_timer.setSingleShot(True)
        self._wait_timer.timeout.connect(self._show_dino)

        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(20, 20, 20, 20)

        layout.addWidget(QLabel("Download F1 Data", objectName="section"))

        # Source selector
        src_row = QHBoxLayout()
        src_row.addWidget(QLabel("Source:", objectName="muted"))
        self.source_combo = HoverComboBox()
        self.source_combo.addItem("Race History — Ergast (1950–present)", "ergast")
        self.source_combo.addItem("Lap Telemetry — FastF1/OpenF1 (2018–present)", "openf1")
        self.source_combo.currentIndexChanged.connect(self._on_source_change)
        src_row.addWidget(self.source_combo)
        src_row.addStretch()
        layout.addLayout(src_row)

        self.source_desc = QLabel(
            "Race results, qualifying, standings for every season since 1950.",
            objectName="muted"
        )
        layout.addWidget(self.source_desc)

        spin_style = "background:#1E1E2E;color:#F0F0F0;border:1px solid #2a2a3a;padding:4px 8px;border-radius:5px;"
        ctrl = QHBoxLayout()
        ctrl.addWidget(QLabel("Season:"))
        self.year_spin = QSpinBox()
        self.year_spin.setRange(1950, datetime.date.today().year)
        self.year_spin.setValue(2024)
        self.year_spin.setStyleSheet(spin_style)
        self.year_spin.valueChanged.connect(self._refresh_rounds)
        ctrl.addWidget(self.year_spin)

        self.gp_label = QLabel("Grand Prix:")
        ctrl.addWidget(self.gp_label)
        self.round_combo = HoverComboBox()
        self.round_combo.setMinimumWidth(220)
        self.round_combo.setMaxVisibleItems(5)
        ctrl.addWidget(self.round_combo)
        ctrl.addStretch()
        layout.addLayout(ctrl)
        self._refresh_rounds(self.year_spin.value())

        self.progress = QProgressBar()
        self.progress.setRange(0, 0)  # indeterminate
        self.progress.setVisible(False)
        layout.addWidget(self.progress)

        self.log_view = QTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setMaximumHeight(160)
        self.log_view.setStyleSheet("background:#0d0d15;color:#ccc;font-family:monospace;font-size:11px;border-radius:6px;")
        layout.addWidget(self.log_view)

        self._dino = DinoGame()
        self._dino.hide()
        layout.addWidget(self._dino)

        btn_row = QHBoxLayout()
        self.start_btn = QPushButton("Start Download")
        self.start_btn.clicked.connect(self._start)
        self.close_btn = QPushButton("Close", objectName="secondary")
        self.close_btn.clicked.connect(self.accept)
        btn_row.addWidget(self.start_btn)
        btn_row.addWidget(self.close_btn)
        layout.addLayout(btn_row)

    def _on_source_change(self):
        is_ergast = self.source_combo.currentData() == "ergast"
        if is_ergast:
            self.source_desc.setText(
                "Race results, qualifying, standings for every season since 1950."
            )
            self.year_spin.setRange(1950, datetime.date.today().year)
            self.gp_label.hide()
            self.round_combo.hide()
        else:
            self.source_desc.setText(
                "Lap-by-lap telemetry for strategy analysis. FastF1 for 2018–2022, OpenF1 for 2023+."
            )
            self.year_spin.setRange(2018, datetime.date.today().year)
            self.year_spin.setValue(max(self.year_spin.value(), 2018))
            self.gp_label.show()
            self.round_combo.show()

    def _refresh_rounds(self, year: int):
        self.round_combo.clear()
        self.round_combo.addItem("Full season", 0)
        schedule = fetch_schedule(year)
        for rnum, name, city in schedule:
            label = f"R{rnum} – {city}" if city else f"R{rnum} – {name}"
            self.round_combo.addItem(label, rnum)

    def _start(self):
        self.year_spin.interpretText()
        year = self.year_spin.value()
        source = self.source_combo.currentData()
        self.start_btn.setEnabled(False)
        self.progress.setVisible(True)
        self.log_view.clear()

        if source == "ergast":
            self.log_view.append(f"Downloading {year} season from Ergast…\n")
            self.worker = ErgastWorker(year)
        else:
            round_num = self.round_combo.currentData() or None
            self.log_view.append(
                f"Starting ETL — {year} {'Round ' + str(round_num) if round_num else 'full season'}…\n"
            )
            self.worker = ETLWorker(year, round_num)

        self.worker.log.connect(lambda msg: self.log_view.append(msg))
        self.worker.finished.connect(self._done)
        self.worker.start()
        self._dino.hide()
        self._wait_timer.start(60_000)  # show dino after 60s

    def _show_dino(self):
        self._dino.show()
        self._dino.canvas.setFocus()
        self.adjustSize()

    def _done(self, success: bool):
        self._wait_timer.stop()
        self._dino.hide()
        self.progress.setVisible(False)
        self.start_btn.setEnabled(True)
        if success:
            self.year_spin.interpretText()
            self.log_view.append("\nDone! Data is now live in the app.")
            self.data_ready.emit(self.year_spin.value())
        else:
            self.log_view.append("\nFailed — check the log above.")


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("F1 Analytics")
        self.setMinimumSize(1100, 720)

        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Top bar
        topbar = QWidget()
        topbar.setFixedHeight(56)
        topbar.setStyleSheet("background:#000000;border-bottom:1px solid rgba(232,0,45,0.4);")
        tb_layout = QHBoxLayout(topbar)
        tb_layout.setContentsMargins(20, 0, 20, 0)

        import os
        logo_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "f1logo.png")
        logo = QLabel()
        pixmap = QPixmap(logo_path)
        if not pixmap.isNull():
            import numpy as np
            img = pixmap.toImage().convertToFormat(QImage.Format.Format_ARGB32)
            ptr = img.bits()
            ptr.setsize(img.sizeInBytes())
            arr = np.frombuffer(ptr, dtype=np.uint8).reshape((img.height(), img.width(), 4)).copy()
            # ARGB: indices 3=A, 2=R, 1=G, 0=B
            light = (arr[:, :, 2] > 160) & (arr[:, :, 1] > 160) & (arr[:, :, 0] > 160)
            arr[light, 3] = 0
            result = QImage(arr.tobytes(), img.width(), img.height(), QImage.Format.Format_ARGB32)
            pixmap = QPixmap.fromImage(result)
            logo.setPixmap(pixmap.scaledToHeight(36, Qt.TransformationMode.SmoothTransformation))
        else:
            logo.setText('<span style="color:#E8002D;font-weight:800;font-size:18px;">F1</span>'
                         '<span style="font-size:16px;font-weight:600;"> Analytics</span>')
            logo.setTextFormat(Qt.TextFormat.RichText)
        tb_layout.addWidget(logo)
        tb_layout.addStretch()

        dl_btn = QPushButton("⬇  Download Data")
        dl_btn.clicked.connect(self._open_download)
        tb_layout.addWidget(dl_btn)
        root.addWidget(topbar)

        # Tabs
        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)

        self.race_tab = RaceStatsTab()
        self.strategy_tab = StrategyTab()
        self.academy_tab = AcademyTab()

        self.tabs.addTab(self.race_tab, "Race Stats")
        self.tabs.addTab(self.strategy_tab, "Strategy")
        self.tabs.addTab(self.academy_tab, "F1 Academy")
        root.addWidget(self.tabs)

    def _switch_to_downloaded_year(self, year: int):
        """Select the just-downloaded year in both tabs."""
        for combo in (self.race_tab.year_combo, self.strategy_tab.year_combo):
            idx = combo.findData(year)
            if idx >= 0:
                combo.setCurrentIndex(idx)

    def _open_download(self):
        dlg = DownloadDialog(self)
        dlg.data_ready.connect(self.race_tab.refresh)
        dlg.data_ready.connect(self.strategy_tab.refresh)
        dlg.data_ready.connect(self._switch_to_downloaded_year)
        dlg.exec()
