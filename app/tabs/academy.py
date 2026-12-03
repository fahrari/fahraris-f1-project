from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QComboBox,
    QTableWidget, QTableWidgetItem, QHeaderView, QFrame, QGridLayout,
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor

from app.widgets.chart import ChartCanvas

F1_ACADEMY_DATA = {
    2023: {
        "champion": "Marta Garcia",
        "drivers": [
            ("Marta Garcia", "🇪🇸", "Prema", 232, 7, 11, True),
            ("Abbi Pulling", "🇬🇧", "Rodin Carlin", 171, 2, 7, False),
            ("Hamda Al Qubaisi", "🇦🇪", "Prema", 157, 1, 6, False),
            ("Nerea Marti", "🇪🇸", "ART Grand Prix", 136, 1, 5, False),
            ("Chloe Chambers", "🇺🇸", "Rodin Carlin", 118, 1, 3, False),
            ("Bianca Bustamante", "🇵🇭", "ART Grand Prix", 95, 0, 2, False),
            ("Megan Gilkes", "🇨🇦", "Campos Racing", 85, 0, 1, False),
            ("Lena Buhler", "🇨🇭", "Campos Racing", 73, 0, 1, False),
            ("Shabnam Rousseau", "🇫🇷", "Phoebe Motorsport", 60, 0, 0, False),
            ("Amna Al Qubaisi", "🇦🇪", "Phoebe Motorsport", 42, 0, 0, False),
            ("Doriane Pin", "🇫🇷", "ART Grand Prix", 38, 0, 0, False),
            ("Maya Weug", "🇧🇪", "Prema", 29, 0, 0, False),
        ],
        "highlights": [
            "Inaugural F1 Academy season",
            "Marta Garcia dominated with 7 wins from 21 races",
            "Supported F1 GPs at Austin, Las Vegas & Abu Dhabi",
            "Part of the FIA Women in Motorsport initiative",
            "All cars run identical Tatuus T-421 chassis",
        ],
    },
    2024: {
        "champion": "Nerea Marti",
        "drivers": [
            ("Nerea Marti", "🇪🇸", "Rodin Carlin", 198, 5, 10, True),
            ("Abbi Pulling", "🇬🇧", "Rodin Carlin", 182, 4, 9, False),
            ("Hamda Al Qubaisi", "🇦🇪", "Prema", 161, 2, 7, False),
            ("Bianca Bustamante", "🇵🇭", "Prema", 134, 1, 5, False),
            ("Marta Garcia", "🇪🇸", "ART Grand Prix", 128, 2, 6, False),
            ("Chloe Chambers", "🇺🇸", "MP Motorsport", 102, 0, 3, False),
            ("Doriane Pin", "🇫🇷", "ART Grand Prix", 95, 1, 3, False),
            ("Lena Buhler", "🇨🇭", "Campos Racing", 78, 0, 2, False),
            ("Maya Weug", "🇧🇪", "Campos Racing", 65, 0, 1, False),
            ("Megan Gilkes", "🇨🇦", "MP Motorsport", 58, 0, 1, False),
            ("Amna Al Qubaisi", "🇦🇪", "Prema", 44, 0, 0, False),
            ("Juliette Florentin", "🇫🇷", "ART Grand Prix", 32, 0, 0, False),
        ],
        "highlights": [
            "Nerea Marti claimed the 2024 championship",
            "Expanded TV coverage across more territories",
            "Increased prize fund and F1 team involvement",
            "Several drivers linked to F1 junior programmes",
            "More F1 weekend support slots than 2023",
        ],
    },
}


class AcademyTab(QWidget):
    def __init__(self):
        super().__init__()
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(14)

        # Header
        title = QLabel("F1 Academy")
        title.setObjectName("header")
        layout.addWidget(title)
        sub = QLabel("FIA-backed all-female series developing the next generation of motorsport talent.")
        sub.setObjectName("muted")
        layout.addWidget(sub)

        # Year selector
        ctrl = QHBoxLayout()
        ctrl.addWidget(QLabel("Season", objectName="muted"))
        self.year_combo = QComboBox()
        self.year_combo.addItem("2024", 2024)
        self.year_combo.addItem("2023", 2023)
        self.year_combo.currentIndexChanged.connect(self._load)
        ctrl.addWidget(self.year_combo)
        ctrl.addStretch()
        layout.addLayout(ctrl)

        # Champion banner
        self.champion_lbl = QLabel()
        self.champion_lbl.setObjectName("champion")
        self.champion_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.champion_lbl.setStyleSheet(
            "background:#1E1E2E;border:1px solid rgba(255,215,0,0.4);"
            "border-radius:10px;padding:12px;"
        )
        layout.addWidget(self.champion_lbl)

        # Highlights
        self.highlights_grid = QGridLayout()
        self.highlights_grid.setSpacing(8)
        layout.addLayout(self.highlights_grid)

        # Chart + table split
        self.chart = ChartCanvas(height=3)
        layout.addWidget(self.chart)

        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(["Pos", "Driver", "Flag", "Team", "Points", "Wins", "Podiums"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        layout.addWidget(self.table)

        self._load()

    def _load(self):
        year = self.year_combo.currentData()
        data = F1_ACADEMY_DATA[year]

        # Champion banner
        self.champion_lbl.setText(f" {year} Champion  —  {data['champion']}")

        # Clear highlights
        while self.highlights_grid.count():
            item = self.highlights_grid.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        for i, h in enumerate(data["highlights"]):
            lbl = QLabel(h)
            lbl.setStyleSheet(
                "background:#1E1E2E;border:1px solid #2a2a3a;"
                "border-radius:8px;padding:8px 12px;font-size:12px;color:#ccc;"
            )
            self.highlights_grid.addWidget(lbl, i // 3, i % 3)

        drivers = data["drivers"]

        # Chart
        self.chart.clear()
        names = [d[0].split()[-1] for d in drivers]
        points = [d[3] for d in drivers]
        colors = ["#FFD700" if d[6] else "#E8002D" for d in drivers]
        self.chart.ax.bar(names, points, color=colors, width=0.6)
        self.chart.ax.set_ylabel("Points", color="#888", fontsize=9)
        self.chart.ax.tick_params(axis="x", rotation=30, labelsize=8, colors="#ccc")
        self.chart.ax.tick_params(axis="y", labelsize=8, colors="#888")
        self.chart.fig.tight_layout(pad=1)
        self.chart.draw()

        # Table
        self.table.setRowCount(len(drivers))
        for i, (name, flag, team, pts, wins, pods, champ) in enumerate(drivers):
            pos_item = QTableWidgetItem(str(i + 1))
            pos_item.setForeground(QColor("#E8002D"))
            self.table.setItem(i, 0, pos_item)

            name_item = QTableWidgetItem(("" if champ else "") + name)
            if champ:
                name_item.setForeground(QColor("#FFD700"))
            self.table.setItem(i, 1, name_item)
            self.table.setItem(i, 2, QTableWidgetItem(flag))
            self.table.setItem(i, 3, QTableWidgetItem(team))
            self.table.setItem(i, 4, QTableWidgetItem(str(pts)))
            self.table.setItem(i, 5, QTableWidgetItem(str(wins)))
            self.table.setItem(i, 6, QTableWidgetItem(str(pods)))
