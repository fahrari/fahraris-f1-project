from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QTableWidget, QTableWidgetItem, QHeaderView, QScrollArea,
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor
import pandas as pd

import httpx
from app.db import query, available_years, available_rounds
from app.widgets.chart import ChartCanvas
from app.widgets.hover_combo import HoverComboBox

COMPOUND_COLORS = {
    "SOFT": "#E8002D", "MEDIUM": "#FFF200", "HARD": "#EBEBEB",
    "INTERMEDIATE": "#39B54A", "WET": "#0067FF", "UNKNOWN": "#888",
}


class StrategyTab(QWidget):
    def __init__(self):
        super().__init__()
        self._build_ui()

    def _build_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")

        page = QWidget()
        page.setStyleSheet("background: transparent;")
        layout = QVBoxLayout(page)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(14)

        title = QLabel("Strategy Analyzer")
        title.setObjectName("header")
        layout.addWidget(title)

        ctrl = QHBoxLayout()
        ctrl.setSpacing(16)
        self.year_combo = HoverComboBox()
        self.year_combo.currentIndexChanged.connect(self._on_year_change)
        self.round_combo = HoverComboBox()
        self.round_combo.setMinimumWidth(240)
        self.round_combo.currentIndexChanged.connect(self._load)

        ctrl.addWidget(QLabel("Season", objectName="muted"))
        ctrl.addWidget(self.year_combo)
        ctrl.addWidget(QLabel("Grand Prix", objectName="muted"))
        ctrl.addWidget(self.round_combo)
        ctrl.addStretch()
        layout.addLayout(ctrl)

        layout.addWidget(QLabel("Tyre Compound Usage", objectName="section"))
        self.tyre_chart = ChartCanvas(height=2.0)
        layout.addWidget(self.tyre_chart)
        self._no_data_label = QLabel(
            "No tyre data for this session.\n"
            "Re-download this season in Download Data to get compound information."
        )
        self._no_data_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._no_data_label.setObjectName("muted")
        self._no_data_label.hide()
        layout.addWidget(self._no_data_label)

        layout.addWidget(QLabel("Stint Summary", objectName="section"))
        self.stint_table = QTableWidget(0, 6)
        self.stint_table.setHorizontalHeaderLabels(["Driver", "Team", "Compound", "Stint", "Avg Lap (s)", "Laps"])
        self.stint_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.stint_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.stint_table.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.stint_table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        layout.addWidget(self.stint_table)
        layout.addStretch()

        scroll.setWidget(page)
        outer.addWidget(scroll)
        self.refresh()

    def refresh(self, _year: int = None):
        years = list(available_years())  # parquet years (OpenF1 / FastF1)
        # Also include Ergast years that have pit stop data (pre-2018 fallback)
        try:
            from etl.ergast_etl import years_with_pitstop_data
            all_years = sorted(set(years) | set(years_with_pitstop_data()), reverse=True)
        except Exception:
            all_years = sorted(set(years), reverse=True)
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
        rounds = available_rounds(year)
        if not rounds:
            # Fall back to Ergast SQLite for pre-2018 or non-parquet years
            try:
                from etl.ergast_etl import _connect, DB_PATH, season_downloaded
                if DB_PATH.exists() and season_downloaded(year):
                    con = _connect()
                    rows = con.execute(
                        "SELECT round, name FROM races WHERE year=? ORDER BY round",
                        (year,)
                    ).fetchall()
                    con.close()
                    rounds = [(r[0], r[1]) for r in rows]
            except Exception:
                pass
        self.round_combo.blockSignals(True)
        self.round_combo.clear()
        for rnum, name in rounds:
            self.round_combo.addItem(f"R{rnum} – {name}", rnum)
        self.round_combo.blockSignals(False)
        self._load()

    def _fetch_finish_order(self, year: int, rnum: int) -> list[str]:
        """Return driver 3-letter codes in finishing order (1st to last)."""
        try:
            url = f"https://api.jolpi.ca/ergast/f1/{year}/{rnum}/results.json"
            resp = httpx.get(url, timeout=8)
            resp.raise_for_status()
            races = resp.json()["MRData"]["RaceTable"]["Races"]
            if races:
                return [
                    r["Driver"].get("code", r["Driver"]["familyName"][:3].upper())
                    for r in races[0]["Results"]
                ]
        except Exception:
            pass
        return []

    def _load(self):
        year = self.year_combo.currentData()
        rnum = self.round_combo.currentData()
        if not year or not rnum:
            return
        self._no_data_label.hide()

        # Check if parquet data exists for this round (even without compound)
        from etl.load import parquet_exists, parquet_has_compound
        has_parquet = parquet_exists(year, rnum, "R")

        # Try parquet (OpenF1 2023+ or FastF1 2018-2022)
        df = pd.DataFrame()
        if has_parquet:
            if not parquet_has_compound(year, rnum, "R"):
                # Parquet exists but compound data is missing — needs re-download
                self._no_data_label.setText(
                    "Tyre compound data missing for this session.\n"
                    "Re-download this season in Download Data → Lap Telemetry to fix it."
                )
                self._no_data_label.show()
                return
            try:
                df = query(f"""
                    SELECT Driver, ANY_VALUE(Team) AS Team, Compound, Stint,
                           AVG(LapTime_s) AS avg_lap,
                           COUNT(*) AS laps
                    FROM laps
                    WHERE year={year} AND round={rnum} AND session='R'
                      AND Compound IS NOT NULL
                      AND Compound != 'UNKNOWN'
                    GROUP BY Driver, Compound, Stint
                    ORDER BY Driver, Stint
                """)
            except Exception:
                pass

        if df.empty and not has_parquet:
            # No parquet at all — try Ergast pit stop fallback (pre-2018)
            df = self._load_ergast_stints(year, rnum)

        if df.empty:
            self._no_data_label.setText(
                "No tyre data for this session.\n"
                "Download lap telemetry via Download Data to see strategy."
            )
            self._no_data_label.show()
            return

        # Sort by finishing position (winner first)
        finish_order = self._fetch_finish_order(year, rnum)
        if finish_order:
            pos_map = {driver: i for i, driver in enumerate(finish_order)}
            df["_pos"] = df["Driver"].map(lambda d: pos_map.get(d, 999))
            df = df.sort_values(["_pos", "Stint"]).drop(columns=["_pos"])

        has_compound = "Compound" in df.columns and df["Compound"].notna().any()

        # Tyre usage chart — horizontal bars work better on a wide canvas
        self.tyre_chart.clear()
        ax = self.tyre_chart.ax
        if has_compound:
            compound_counts = df.groupby("Compound")["laps"].sum().sort_values()
            compounds = compound_counts.index.tolist()
            counts = compound_counts.values.tolist()
            colors = [COMPOUND_COLORS.get(c, "#888") for c in compounds]
            # Size chart to fit rows (0.55 inch per compound, min 1.6)
            chart_h = max(1.6, len(compounds) * 0.55 + 0.7)
            self.tyre_chart.set_height(chart_h)
            bars = ax.barh(compounds, counts, color=colors, height=0.35)
            ax.set_xlabel("Total Laps", color="#888", fontsize=10)
            ax.set_xlim(0, max(counts) * 1.18)
            ax.tick_params(colors="#ccc", labelsize=11)
            # Value labels on bars
            for bar, count in zip(bars, counts):
                ax.text(
                    bar.get_width() + max(counts) * 0.015,
                    bar.get_y() + bar.get_height() / 2,
                    str(int(count)), va="center", color="#ccc", fontsize=10
                )
        else:
            # No compound info — show stints per driver
            stint_counts = df.groupby("Driver")["Stint"].max().sort_values()
            rows = len(stint_counts)
            self.tyre_chart.set_height(max(3.0, rows * 0.35 + 1.0))
            ax.barh(stint_counts.index.tolist(), stint_counts.values.tolist(),
                    color="#444", height=0.5)
            ax.set_xlabel("Stints", color="#888", fontsize=10)
            ax.tick_params(colors="#ccc", labelsize=8)
        self.tyre_chart.fig.tight_layout(pad=1.5)
        self.tyre_chart.draw()

        # Stint table
        self.stint_table.setRowCount(0)
        self.stint_table.setRowCount(len(df))
        for i, (_, row) in enumerate(df.iterrows()):
            self.stint_table.setItem(i, 0, QTableWidgetItem(str(row["Driver"])))
            team = str(row.get("Team") or "")
            self.stint_table.setItem(i, 1, QTableWidgetItem(team if team != "nan" else ""))
            compound = str(row.get("Compound") or "–")
            c_item = QTableWidgetItem(compound if compound != "nan" else "–")
            c_item.setForeground(QColor(COMPOUND_COLORS.get(compound, "#888")))
            self.stint_table.setItem(i, 2, c_item)
            self.stint_table.setItem(i, 3, QTableWidgetItem(str(int(row["Stint"]))))
            avg = f"{row['avg_lap']:.3f}" if row.get("avg_lap") and not pd.isna(row["avg_lap"]) else "–"
            self.stint_table.setItem(i, 4, QTableWidgetItem(avg))
            self.stint_table.setItem(i, 5, QTableWidgetItem(str(int(row["laps"]))))

        h = self.stint_table.horizontalHeader().height()
        for r in range(self.stint_table.rowCount()):
            h += self.stint_table.rowHeight(r)
        self.stint_table.setFixedHeight(h + 2)

    def _load_ergast_stints(self, year: int, rnum: int) -> pd.DataFrame:
        """Build stint rows from Ergast pit stop data for pre-2018 seasons."""
        try:
            from etl.ergast_etl import _connect, DB_PATH, season_downloaded
            if not (DB_PATH.exists() and season_downloaded(year)):
                return pd.DataFrame()
            con = _connect()
            # Get finishing order and driver ids
            results = con.execute(
                "SELECT position, driver FROM results WHERE year=? AND round=? ORDER BY position",
                (year, rnum)
            ).fetchall()
            # Get pit stop laps per driver
            pitstops = con.execute(
                "SELECT driver, stop, lap FROM pitstops WHERE year=? AND round=? ORDER BY driver, stop",
                (year, rnum)
            ).fetchall()
            # Get total laps for the race
            race_laps = con.execute(
                "SELECT MAX(laps) FROM results WHERE year=? AND round=?", (year, rnum)
            ).fetchone()
            con.close()

            if not results:
                return pd.DataFrame()

            total_laps = int(race_laps[0]) if race_laps and race_laps[0] else 70

            # Build a stop-lap map per driver
            stops_by_driver: dict[str, list[int]] = {}
            for driver, stop, lap in pitstops:
                stops_by_driver.setdefault(driver, []).append(lap)

            # driver_id → 3-letter code from results (use last name initials as fallback)
            driver_ids = [r[1] for r in results]

            rows = []
            for driver_id in driver_ids:
                stop_laps = sorted(stops_by_driver.get(driver_id, []))
                # Boundaries: [1, stop1, stop2, ..., total_laps]
                boundaries = [1] + stop_laps + [total_laps]
                for stint_num in range(len(boundaries) - 1):
                    lap_start = boundaries[stint_num]
                    lap_end = boundaries[stint_num + 1]
                    rows.append({
                        "Driver": driver_id,
                        "Compound": None,
                        "Stint": stint_num + 1,
                        "avg_lap": None,
                        "laps": lap_end - lap_start + (0 if stint_num > 0 else 0),
                    })

            if not rows:
                return pd.DataFrame()
            return pd.DataFrame(rows)
        except Exception:
            return pd.DataFrame()
