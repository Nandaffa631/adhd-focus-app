# main.py - entrypoint Fokus v2
# Jalankan: python main.py
import sys

from PyQt5 import QtCore, QtGui, QtWidgets


def make_icon():
    """Ikon digambar pakai QPainter, jadi gak butuh file aset."""
    icon = QtGui.QIcon()
    for size in (16, 32, 48, 64, 128, 256):
        pm = QtGui.QPixmap(size, size)
        pm.fill(QtCore.Qt.transparent)
        p = QtGui.QPainter(pm)
        p.setRenderHint(QtGui.QPainter.Antialiasing)
        g = QtGui.QLinearGradient(0, 0, size, size)
        g.setColorAt(0, QtGui.QColor("#8b5cf6"))
        g.setColorAt(1, QtGui.QColor("#22d3ee"))
        p.setBrush(g)
        p.setPen(QtCore.Qt.NoPen)
        p.drawRoundedRect(QtCore.QRectF(0, 0, size, size), size * 0.24, size * 0.24)
        pen = QtGui.QPen(QtGui.QColor(255, 255, 255, 235), size * 0.11)
        pen.setCapStyle(QtCore.Qt.RoundCap)
        p.setPen(pen)
        p.setBrush(QtCore.Qt.NoBrush)
        r = size * 0.5 * 0.62
        c = size / 2
        p.drawArc(QtCore.QRectF(c - r, c - r, 2 * r, 2 * r), 90 * 16, -270 * 16)
        p.end()
        icon.addPixmap(pm)
    return icon


def pick_font(app):
    import theme
    wanted = [f.strip().strip("'\"") for f in theme.FONT_STACK.split(",")]
    have = set(QtGui.QFontDatabase().families())
    for name in wanted:
        if name in have:
            f = QtGui.QFont(name)
            f.setPixelSize(14)
            app.setFont(f)
            return


def main():
    # harus sebelum QApplication dibuat, kalau nggak gak ada efeknya
    QtWidgets.QApplication.setAttribute(QtCore.Qt.AA_EnableHighDpiScaling, True)
    QtWidgets.QApplication.setAttribute(QtCore.Qt.AA_UseHighDpiPixmaps, True)

    app = QtWidgets.QApplication(sys.argv)
    app.setApplicationName("Fokus")
    app.setOrganizationName("FokusApp")
    app.setWindowIcon(make_icon())

    import theme
    from data_manager import load_data
    from ui_timer import MainWindow

    data = load_data()
    pick_font(app)
    theme.apply_theme(app, bool(data.get("settings", {}).get("dark_mode", True)))

    w = MainWindow(data)
    w.setWindowIcon(app.windowIcon())
    w.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
