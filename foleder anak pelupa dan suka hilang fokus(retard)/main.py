# main.py - entrypoint for modular ADHD-Focus app
# Run with: python main.py

import sys
from PyQt5 import QtWidgets
from data_manager import load_data
from ui_timer import MainWindow
from themes import LIGHT_QSS, DARK_QSS

def main():
    data = load_data()
    app = QtWidgets.QApplication(sys.argv)
    # High DPI
    try:
        QtWidgets.QApplication.setAttribute(QtWidgets.QApplication.AA_EnableHighDpiScaling, True)
        QtWidgets.QApplication.setAttribute(QtWidgets.QApplication.AA_UseHighDpiPixmaps, True)
    except Exception:
        pass

    # Apply theme
    if data.get("settings", {}).get("dark_mode", False):
        app.setStyleSheet(DARK_QSS)
    else:
        app.setStyleSheet(LIGHT_QSS)

    w = MainWindow(data)
    w.show()
    sys.exit(app.exec_())

if __name__ == "__main__":
    main()