import sys
import os
from PyQt6.QtWidgets import QApplication
from PyQt6.QtGui import QFontDatabase
from app.main_window import MainWindow
from app.welcome import WelcomeScreen
from app.style import DARK_STYLE


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Fahriye's F1 Project")

    fonts_dir = os.path.join(os.path.dirname(__file__), "edge_racer")
    for fname in ("edgeracer.ttf", "edgeracertitle.ttf"):
        QFontDatabase.addApplicationFont(os.path.join(fonts_dir, fname))

    cool_dir = os.path.join(os.path.dirname(__file__), "coolvetica")
    for fname in ("Coolvetica Rg.otf", "Coolvetica Rg It.otf", "Coolvetica Hv Comp.otf"):
        QFontDatabase.addApplicationFont(os.path.join(cool_dir, fname))

    app.setStyleSheet(DARK_STYLE)

    main_window = MainWindow()

    def launch():
        main_window.show()
        main_window.race_tab.play_intro()

    welcome = WelcomeScreen(on_enter=launch)
    welcome.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
