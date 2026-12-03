from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QComboBox,
    QTableWidget, QTableWidgetItem, QSplitter, QHeaderView,
    QScrollArea,
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QTimer
from PyQt6.QtGui import QColor
import httpx

from app.db import query, available_years, available_rounds
from app.schedule import fetch_schedule
from etl.ergast_etl import downloaded_years
from app.widgets.chart import ChartCanvas
from app.widgets.hover_combo import HoverComboBox
from app.widgets.typewriter_label import TypewriterLabel

TEAM_COLORS = {
    "red bull": "#3671C6", "ferrari": "#E8002D", "mercedes": "#27F4D2",
    "mclaren": "#FF8000", "aston martin": "#358C75", "alpine": "#FF87BC",
    "williams": "#64C4FF", "rb": "#6692FF", "sauber": "#52E252", "haas": "#B6BABD",
}
def team_color(team: str) -> str:
    if not team:
        return "#888"
    t = team.lower()
    for k, v in TEAM_COLORS.items():
        if k in t:
            return v
    return "#888"


class FetchWorker(QThread):
    done = pyqtSignal(list, str, list)  # results, location, standings

    def __init__(self, year: int, round_num: int):
        super().__init__()
        self.year = year
        self.round_num = round_num

    def run(self):
        results, location = self._fetch_results()
        standings = self._fetch_standings()
        self.done.emit(results, location, standings)

    def _fetch_results(self):
        # Try local SQLite first
        try:
            from etl.ergast_etl import _connect, DB_PATH, season_downloaded
            if DB_PATH.exists() and season_downloaded(self.year):
                con = _connect()
                race_row = con.execute(
                    "SELECT name, city, country FROM races WHERE year=? AND round=?",
                    (self.year, self.round_num)
                ).fetchone()
                rows = con.execute(
                    "SELECT position, driver, constructor, grid, points, status, laps "
                    "FROM results WHERE year=? AND round=? ORDER BY position",
                    (self.year, self.round_num)
                ).fetchall()
                con.close()
                if rows:
                    location = ""
                    if race_row:
                        location = ", ".join(filter(None, [race_row[1], race_row[2]]))
                    results = [
                        {
                            "position": str(r[0]), "points": str(r[4]),
                            "grid": str(r[3]), "status": r[5],
                            "Driver": {"givenName": r[1].split()[0],
                                       "familyName": " ".join(r[1].split()[1:])},
                            "Constructor": {"name": r[2]},
                        }
                        for r in rows
                    ]
                    return results, location
        except Exception:
            pass

        # Fall back to live API
        try:
            url = f"https://api.jolpi.ca/ergast/f1/{self.year}/{self.round_num}/results.json"
            resp = httpx.get(url, timeout=10)
            resp.raise_for_status()
            races = resp.json()["MRData"]["RaceTable"]["Races"]
            if not races:
                return [], ""
            race = races[0]
            loc = race.get("Circuit", {}).get("Location", {})
            location = ", ".join(filter(None, [loc.get("locality", ""), loc.get("country", "")]))
            return race["Results"], location
        except Exception:
            return [], ""

    def _fetch_standings(self):
        # Try local SQLite first
        try:
            from etl.ergast_etl import _connect, DB_PATH, season_downloaded
            if DB_PATH.exists() and season_downloaded(self.year):
                con = _connect()
                rows = con.execute(
                    "SELECT position, driver, constructor, points, wins "
                    "FROM driver_standings WHERE year=? AND round=? ORDER BY position",
                    (self.year, self.round_num)
                ).fetchall()
                con.close()
                if rows:
                    return [
                        {
                            "position": str(r[0]),
                            "Driver": {"familyName": r[1].split()[-1],
                                       "givenName": r[1].split()[0]},
                            "Constructors": [{"name": r[2]}],
                            "points": str(r[3]), "wins": str(r[4]),
                        }
                        for r in rows
                    ]
        except Exception:
            pass

        # Fall back to live API
        try:
            url = f"https://api.jolpi.ca/ergast/f1/{self.year}/{self.round_num}/driverStandings.json"
            resp = httpx.get(url, timeout=10)
            resp.raise_for_status()
            lists = resp.json()["MRData"]["StandingsTable"]["StandingsLists"]
            if not lists:
                return []
            return lists[0]["DriverStandings"]
        except Exception:
            return []


class LoadingWidget(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self._dots = 0
        self._label = QLabel("Loading")
        self._label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._label.setStyleSheet("font-size: 18px; font-weight: 600; color: #888;")
        layout.addWidget(self._label)

        sub = QLabel("Fetching race data from Ergast…")
        sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        sub.setObjectName("muted")
        layout.addWidget(sub)

        # Animated red bar
        bar_container = QWidget()
        bar_container.setFixedSize(200, 4)
        bar_container.setStyleSheet("background: #1a1a1a; border-radius: 2px;")
        bar_layout = QHBoxLayout(bar_container)
        bar_layout.setContentsMargins(0, 0, 0, 0)
        self._bar = QWidget(bar_container)
        self._bar.setFixedHeight(4)
        self._bar.setStyleSheet("background: #E8002D; border-radius: 2px;")
        self._bar.setFixedWidth(0)
        bar_layout.addWidget(self._bar)
        layout.addWidget(bar_container, alignment=Qt.AlignmentFlag.AlignCenter)

        self._bar_width = 0
        self._bar_growing = True
        self._timer = QTimer(self)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._tick)

    def start(self):
        self._bar_width = 0
        self._bar_growing = True
        self._timer.start()

    def stop(self):
        self._timer.stop()

    def _tick(self):
        if self._bar_growing:
            self._bar_width = min(200, self._bar_width + 3)
            if self._bar_width >= 200:
                self._bar_growing = False
        else:
            self._bar_width = max(0, self._bar_width - 3)
            if self._bar_width <= 0:
                self._bar_growing = True
        self._bar.setFixedWidth(self._bar_width)

        self._dots = (self._dots + 1) % 40
        dots = "." * (self._dots // 10 + 1)
        self._label.setText(f"Loading{dots}")


class RaceStatsTab(QWidget):
    def __init__(self):
        super().__init__()
        self._worker = None
        self._ready = False  # don't fetch until window is shown
        self._build_ui()

    def _build_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        # Single scroll area wrapping everything
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")
        self._scroll = scroll

        page = QWidget()
        page.setStyleSheet("background: transparent;")
        layout = QVBoxLayout(page)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(14)

        self._header_title = TypewriterLabel(interval=55)
        self._header_title.setObjectName("header")
        layout.addWidget(self._header_title)

        ctrl = QHBoxLayout()
        ctrl.setSpacing(16)
        self.year_combo = HoverComboBox()
        self.year_combo.currentIndexChanged.connect(self._on_year_change)
        self.round_combo = HoverComboBox()
        self.round_combo.setMinimumWidth(240)
        self.round_combo.setMaxVisibleItems(5)
        self.round_combo.currentIndexChanged.connect(self._start_load)

        ctrl.addWidget(QLabel("Season", objectName="muted"))
        ctrl.addWidget(self.year_combo)
        ctrl.addWidget(QLabel("Grand Prix", objectName="muted"))
        ctrl.addWidget(self.round_combo)
        ctrl.addStretch()
        layout.addLayout(ctrl)

        self.location_label = TypewriterLabel(interval=40)
        self.location_label.setObjectName("muted")
        layout.addWidget(self.location_label)
        self._first_load = True

        # Loading bar sits above content, hidden when not loading
        self._loading = LoadingWidget()
        self._loading.setFixedHeight(120)
        self._loading.hide()
        layout.addWidget(self._loading)

        # Content always in layout, hidden only while loading
        self._content = self._build_content()
        self._content.hide()
        layout.addWidget(self._content)
        layout.addStretch()

        scroll.setWidget(page)
        outer.addWidget(scroll)
        scroll.verticalScrollBar().valueChanged.connect(self._check_chart_visible)
        self.refresh()

    def _check_chart_visible(self):
        if not self._content.isVisible():
            return
        viewport = self._scroll.viewport()
        chart_pos = self.chart.mapTo(viewport, self.chart.rect().topLeft())
        if chart_pos.y() < viewport.height():
            self.chart.trigger()

    def _build_content(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(24)

        # Race results table — expands to show all rows
        self.results_title = TypewriterLabel(interval=30)
        self.results_title.setObjectName("section")
        v.addWidget(self.results_title)
        self.results_table = QTableWidget(0, 6)
        self.results_table.setHorizontalHeaderLabels(
            ["Pos", "Driver", "Team", "Grid", "Points", "Status"])
        self.results_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.results_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.results_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.results_table.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.results_table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        v.addWidget(self.results_table)

        # WDC standings
        self.standings_title = TypewriterLabel(interval=30)
        self.standings_title.setObjectName("section")
        v.addWidget(self.standings_title)
        self.chart = ChartCanvas(height=5)
        self.chart.setMinimumHeight(400)
        v.addWidget(self.chart)
        self.standings_table = QTableWidget(0, 5)
        self.standings_table.setHorizontalHeaderLabels(
            ["Pos", "Driver", "Team", "Points", "Wins"])
        self.standings_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.standings_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.standings_table.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.standings_table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        v.addWidget(self.standings_table)

        return w

    def play_intro(self):
        """Call after the main window is shown — starts header and first data fetch."""
        QTimer.singleShot(200, lambda: self._header_title.set_text("Race Statistics"))
        self._ready = True
        self._start_load()

    def refresh(self, _year: int = None):
        years = available_years()
        all_years = sorted(set(years) | set(downloaded_years()) | {2025, 2024, 2023}, reverse=True)
        self.year_combo.blockSignals(True)
        self.year_combo.clear()
        for y in all_years:
            self.year_combo.addItem(str(y), y)
        self.year_combo.blockSignals(False)
        if all_years:
            self._on_year_change()

    def _on_year_change(self):
        year = self.year_combo.currentData()
        if not year:
            return
        self.round_combo.blockSignals(True)
        self.round_combo.clear()
        schedule = fetch_schedule(year)
        if schedule:
            for rnum, name, city in schedule:
                label = f"R{rnum} – {city}" if city else f"R{rnum} – {name}"
                self.round_combo.addItem(label, rnum)
        else:
            rounds = available_rounds(year)
            if rounds:
                for rnum, name in rounds:
                    self.round_combo.addItem(f"R{rnum} – {name}", rnum)
            else:
                for i in range(1, 25):
                    self.round_combo.addItem(f"Round {i}", i)
        self.round_combo.blockSignals(False)
        self._start_load()

    def _start_load(self):
        if not self._ready:
            return
        year = self.year_combo.currentData()
        rnum = self.round_combo.currentData()
        if not year or not rnum:
            return

        # Cancel any in-flight request
        if self._worker and self._worker.isRunning():
            self._worker.done.disconnect()
            self._worker.quit()

        self._content.hide()
        self._loading.show()
        self._loading.start()
        self._scroll.verticalScrollBar().setValue(0)

        self._worker = FetchWorker(year, rnum)
        self._worker.done.connect(self._on_data)
        self._worker.start()

    def _fit_table(self, table: QTableWidget):
        h = table.horizontalHeader().height()
        for i in range(table.rowCount()):
            h += table.rowHeight(i)
        table.setFixedHeight(h + 2)

    def _on_data(self, results: list, location: str, standings: list):
        self._loading.stop()
        self._populate_results(results)
        self._populate_standings(standings, self.round_combo.currentData())
        self._fit_table(self.results_table)
        self._fit_table(self.standings_table)
        self._loading.hide()
        self._content.show()
        # Animate titles after content is visible
        loc_text = location if location else ""
        QTimer.singleShot(50, lambda: self.location_label.set_text(loc_text))
        QTimer.singleShot(50, lambda: self.results_title.set_text("Race Result — Finishing Order"))
        QTimer.singleShot(500, lambda: self.standings_title.set_text(
            f"WDC Standings — After Round {self.round_combo.currentData()}"
            if standings else "WDC Standings — no data available"
        ))

    def _populate_results(self, results: list):
        self.results_table.setRowCount(len(results))
        for i, r in enumerate(results):
            pos = r.get("position", str(i + 1))
            driver = f"{r['Driver']['givenName']} {r['Driver']['familyName']}"
            team = r["Constructor"]["name"]
            grid = r.get("grid", "–")
            pts = r.get("points", "0")
            status = r.get("status", "–")

            pos_item = QTableWidgetItem(pos)
            pos_item.setForeground(QColor("#E8002D"))
            self.results_table.setItem(i, 0, pos_item)
            self.results_table.setItem(i, 1, QTableWidgetItem(driver))
            team_item = QTableWidgetItem(team)
            team_item.setForeground(QColor(team_color(team)))
            self.results_table.setItem(i, 2, team_item)
            self.results_table.setItem(i, 3, QTableWidgetItem(grid))
            self.results_table.setItem(i, 4, QTableWidgetItem(pts))
            self.results_table.setItem(i, 5, QTableWidgetItem(status))

    def _populate_standings(self, standings: list, round_num: int):
        if not standings:
            return
        top15 = standings[:15]
        names = [s["Driver"]["familyName"] for s in top15]
        points = [float(s["points"]) for s in top15]
        colors = [team_color(s["Constructors"][0]["name"] if s["Constructors"] else "") for s in top15]
        self.chart.animate_barh(names, points, colors)

        self.standings_table.setRowCount(len(standings))
        for i, s in enumerate(standings):
            pos_item = QTableWidgetItem(s.get("position", s.get("positionText", str(i + 1))))
            pos_item.setForeground(QColor("#E8002D"))
            self.standings_table.setItem(i, 0, pos_item)
            driver = f"{s['Driver']['givenName']} {s['Driver']['familyName']}"
            self.standings_table.setItem(i, 1, QTableWidgetItem(driver))
            team = s["Constructors"][0]["name"] if s["Constructors"] else "–"
            self.standings_table.setItem(i, 2, QTableWidgetItem(team))
            self.standings_table.setItem(i, 3, QTableWidgetItem(s["points"]))
            self.standings_table.setItem(i, 4, QTableWidgetItem(s["wins"]))
