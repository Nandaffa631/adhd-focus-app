# theme.py - design system v2: palet, QSS, apply_theme
import os
import tempfile

from PyQt5.QtCore import Qt, QPointF
from PyQt5.QtGui import QColor, QPalette, QPixmap, QPainter, QPen, QPolygonF

FONT_STACK = ("'Segoe UI Variable Display', 'Segoe UI', 'Inter', 'Ubuntu', "
              "'Noto Sans', 'Cantarell', sans-serif")

DARK = {
    "bg": "#0f1117", "bg_alt": "#151826",
    "surface": "#171a23", "surface_hi": "#222634",
    "border": "#2a2f3f",
    "text": "#eceef5", "text_dim": "#a3a9bd", "text_faint": "#8a90a8",
    "accent": "#8b5cf6", "accent_2": "#22d3ee", "accent_text": "#0b0d14",
    "success": "#34d399", "warning": "#fbbf24", "danger": "#f87171",
    "gold": "#fbbf24",
}

LIGHT = {
    "bg": "#f4f5fa", "bg_alt": "#e9ebf5",
    "surface": "#ffffff", "surface_hi": "#eef0f8",
    "border": "#dcdfec",
    "text": "#1b1e2b", "text_dim": "#555b72", "text_faint": "#6b7189",
    "accent": "#7c3aed", "accent_2": "#0e7490", "accent_text": "#ffffff",
    "success": "#047857", "warning": "#b45309", "danger": "#dc2626",
    "gold": "#d97706",
}

_current = dict(DARK)


def palette(dark: bool) -> dict:
    return dict(DARK if dark else LIGHT)


def current() -> dict:
    return _current


def _rgba(hex_str: str, a: float) -> str:
    c = QColor(hex_str)
    return "rgba(%d,%d,%d,%.2f)" % (c.red(), c.green(), c.blue(), a)


def _mix(h1: str, h2: str, t: float) -> str:
    a, b = QColor(h1), QColor(h2)
    r = int(a.red() + (b.red() - a.red()) * t)
    g = int(a.green() + (b.green() - a.green()) * t)
    bl = int(a.blue() + (b.blue() - a.blue()) * t)
    return QColor(r, g, bl).name()


def _icon(kind: str, color: str) -> str:
    """Bikin ikon kecil (chevron / centang) ke file PNG sementara, balikin path buat QSS url()."""
    d = os.path.join(tempfile.gettempdir(), "fokus_icons")
    try:
        os.makedirs(d, exist_ok=True)
        path = os.path.join(d, "%s_%s.png" % (kind, color.lstrip("#")))
        if not os.path.exists(path):
            pm = QPixmap(24, 24)
            pm.fill(Qt.transparent)
            qp = QPainter(pm)
            qp.setRenderHint(QPainter.Antialiasing)
            pen = QPen(QColor(color), 3.2)
            pen.setCapStyle(Qt.RoundCap)
            pen.setJoinStyle(Qt.RoundJoin)
            qp.setPen(pen)
            qp.setBrush(Qt.NoBrush)
            pts = [(5, 9), (12, 16), (19, 9)] if kind == "arrow" else [(5, 12.5), (10, 17.5), (19, 7)]
            qp.drawPolyline(QPolygonF([QPointF(x, y) for x, y in pts]))
            qp.end()
            pm.save(path, "PNG")
        return path.replace("\\", "/")
    except Exception:
        return ""


def build_qss(p: dict) -> str:
    acc, acc2 = p["accent"], p["accent_2"]
    acc_h = _mix(acc, "#ffffff", 0.18)
    acc2_h = _mix(acc2, "#ffffff", 0.18)
    sel = _rgba(acc, 0.25)
    q = """
* { outline: 0; }
QWidget { color: %(text)s; font-family: %(font)s; font-size: 14px; }
QMainWindow, QDialog, QMessageBox { background-color: %(bg)s; }
QLabel { background: transparent; }
QLabel#H1 { font-size: 26px; font-weight: 700; color: %(text)s; }
QLabel#H2 { font-size: 16px; font-weight: 600; color: %(text)s; }
QLabel#Muted { font-size: 12px; color: %(text_dim)s; }
QLabel#Kicker { font-size: 11px; font-weight: 600; letter-spacing: 1.6px; color: %(text_faint)s; }

QFrame#Card { background-color: %(surface)s; border: 1px solid %(border)s; border-radius: 16px; }
QFrame#Card QLabel { background: transparent; }

QPushButton {
    background-color: %(surface_hi)s; color: %(text)s; border: 1px solid transparent;
    border-radius: 10px; padding: 8px 14px; font-weight: 500;
}
QPushButton:hover { background-color: %(hover)s; border-color: %(border)s; }
QPushButton:pressed { background-color: %(border)s; }
QPushButton:focus { border-color: %(accent)s; }
QPushButton:disabled { color: %(text_faint)s; background-color: %(surface)s; }

QPushButton#Primary {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 %(accent)s, stop:1 %(accent_2)s);
    color: %(accent_text)s; font-weight: 700; font-size: 16px;
    border: none; border-radius: 14px; padding: 14px 28px;
}
QPushButton#Primary:hover {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 %(acc_h)s, stop:1 %(acc2_h)s);
}
QPushButton#Primary:pressed {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 %(accent)s, stop:1 %(accent)s);
}
QPushButton#Primary:disabled {
    background: %(surface_hi)s; color: %(text_faint)s;
}

QPushButton#Ghost { background: transparent; border: 1px solid %(border)s; color: %(text)s; }
QPushButton#Ghost:hover { background-color: %(surface_hi)s; }
QPushButton#Ghost:disabled { color: %(text_faint)s; }

QPushButton#Danger {
    background-color: %(danger_bg)s; color: %(danger)s; border: 1px solid %(danger_bd)s; font-weight: 600;
}
QPushButton#Danger:hover { background-color: %(danger_bg_h)s; border-color: %(danger)s; }
QPushButton#Danger:pressed { background-color: %(danger_bd)s; }

QPushButton#Chip {
    background-color: %(surface_hi)s; color: %(text_dim)s; border: 1px solid %(border)s;
    border-radius: 15px; padding: 6px 14px; font-weight: 500;
}
QPushButton#Chip:hover { color: %(text)s; border-color: %(accent)s; }
QPushButton#Chip:checked {
    background-color: %(accent)s; color: %(accent_text)s; border-color: %(accent)s; font-weight: 700;
}

QPushButton#Icon {
    background: transparent; border: none; border-radius: 10px; padding: 0;
    min-width: 36px; max-width: 36px; min-height: 36px; max-height: 36px; font-size: 16px;
}
QPushButton#Icon:hover { background-color: %(surface_hi)s; }
QPushButton#Icon:pressed { background-color: %(border)s; }

QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox, QTextEdit, QPlainTextEdit {
    background-color: %(surface_hi)s; color: %(text)s; border: 1px solid transparent;
    border-radius: 10px; padding: 8px 12px;
    selection-background-color: %(accent)s; selection-color: %(accent_text)s;
}
QLineEdit:hover, QSpinBox:hover, QDoubleSpinBox:hover, QComboBox:hover { border-color: %(border)s; }
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus,
QTextEdit:focus, QPlainTextEdit:focus { border: 1px solid %(accent)s; }
QLineEdit:disabled, QSpinBox:disabled, QComboBox:disabled { color: %(text_faint)s; }
QLineEdit[readOnly="true"] { color: %(text_dim)s; }
QSpinBox::up-button, QSpinBox::down-button,
QDoubleSpinBox::up-button, QDoubleSpinBox::down-button { width: 0; border: none; }
QComboBox::drop-down { border: none; width: 26px; }
QComboBox::down-arrow { image: url(%(arrow_icon)s); width: 12px; height: 12px; margin-right: 10px; }
QComboBox QAbstractItemView {
    background-color: %(surface)s; border: 1px solid %(border)s; border-radius: 10px;
    padding: 4px; selection-background-color: %(sel)s; selection-color: %(text)s; outline: 0;
}

QListWidget, QListView {
    background: transparent; border: none; outline: 0;
}
QListWidget::item { border-radius: 10px; padding: 10px; margin: 1px 0; color: %(text)s; }
QListWidget#TaskList::item { padding: 0; }
QListWidget::item:hover { background-color: %(surface_hi)s; }
QListWidget::item:selected { background-color: %(sel)s; color: %(text)s; }
QListWidget::item:disabled { color: %(text_faint)s; }

QCheckBox, QRadioButton { spacing: 8px; background: transparent; }
QCheckBox::indicator { width: 18px; height: 18px; border-radius: 6px;
    border: 2px solid %(text_faint)s; background: transparent; }
QCheckBox::indicator:hover { border-color: %(accent)s; }
QCheckBox::indicator:checked { background-color: %(accent)s; border-color: %(accent)s; image: url(%(check_icon)s); }
QCheckBox::indicator:disabled { border-color: %(border)s; }
QRadioButton::indicator { width: 18px; height: 18px; border-radius: 10px;
    border: 2px solid %(text_faint)s; background: transparent; }
QRadioButton::indicator:checked { background-color: %(accent)s; border-color: %(accent)s; }

QScrollBar:vertical { background: transparent; width: 8px; margin: 2px; border: none; }
QScrollBar::handle:vertical { background: %(border)s; border-radius: 3px; min-height: 30px; }
QScrollBar::handle:vertical:hover { background: %(text_faint)s; }
QScrollBar:horizontal { background: transparent; height: 8px; margin: 2px; border: none; }
QScrollBar::handle:horizontal { background: %(border)s; border-radius: 3px; min-width: 30px; }
QScrollBar::handle:horizontal:hover { background: %(text_faint)s; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; background: none; border: none; }
QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }
QAbstractScrollArea::corner { background: transparent; border: none; }

QTabWidget::pane { border: none; background: transparent; top: 6px; }
QTabBar { background: transparent; }
QTabBar::tab {
    background: transparent; color: %(text_dim)s; padding: 8px 22px; margin-right: 6px; min-width: 70px;
    border-radius: 16px;
}
QTabBar::tab:hover { color: %(text)s; background-color: %(surface_hi)s; }
QTabBar::tab:selected { background-color: %(accent)s; color: %(accent_text)s; }

QToolTip {
    background-color: %(surface_hi)s; color: %(text)s; border: 1px solid %(border)s;
    border-radius: 8px; padding: 6px 10px;
}

QMenu { background-color: %(surface)s; border: 1px solid %(border)s; border-radius: 10px; padding: 6px; }
QMenu::item { padding: 8px 18px; border-radius: 8px; }
QMenu::item:selected { background-color: %(sel)s; }
QMenu::separator { height: 1px; background: %(border)s; margin: 4px 8px; }

QProgressBar { background-color: %(surface_hi)s; border: none; border-radius: 3px;
    max-height: 6px; min-height: 6px; text-align: center; color: transparent; }
QProgressBar::chunk { border-radius: 3px;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 %(accent)s, stop:1 %(accent_2)s); }

QMessageBox QLabel { color: %(text)s; }
QGroupBox { border: 1px solid %(border)s; border-radius: 12px; margin-top: 14px; padding: 12px; }
QGroupBox::title { subcontrol-origin: margin; left: 12px; padding: 0 6px; color: %(text_dim)s; }
"""
    vals = dict(p)
    vals.update(
        font=FONT_STACK, acc_h=acc_h, acc2_h=acc2_h, sel=sel,
        hover=_mix(p["surface_hi"], p["text"], 0.06),
        danger_bg=_rgba(p["danger"], 0.12), danger_bg_h=_rgba(p["danger"], 0.22),
        danger_bd=_rgba(p["danger"], 0.40),
        arrow_icon=_icon("arrow", p["text_dim"]), check_icon=_icon("check", p["accent_text"]),
    )
    return q % vals


def apply_theme(app, dark: bool) -> dict:
    global _current
    p = palette(dark)
    _current = p
    pal = QPalette()
    pal.setColor(QPalette.Window, QColor(p["bg"]))
    pal.setColor(QPalette.WindowText, QColor(p["text"]))
    pal.setColor(QPalette.Base, QColor(p["surface_hi"]))
    pal.setColor(QPalette.AlternateBase, QColor(p["surface"]))
    pal.setColor(QPalette.Text, QColor(p["text"]))
    pal.setColor(QPalette.Button, QColor(p["surface_hi"]))
    pal.setColor(QPalette.ButtonText, QColor(p["text"]))
    pal.setColor(QPalette.ToolTipBase, QColor(p["surface_hi"]))
    pal.setColor(QPalette.ToolTipText, QColor(p["text"]))
    pal.setColor(QPalette.Highlight, QColor(p["accent"]))
    pal.setColor(QPalette.HighlightedText, QColor(p["accent_text"]))
    pal.setColor(QPalette.PlaceholderText, QColor(p["text_faint"]))
    pal.setColor(QPalette.Disabled, QPalette.Text, QColor(p["text_faint"]))
    pal.setColor(QPalette.Disabled, QPalette.ButtonText, QColor(p["text_faint"]))
    app.setPalette(pal)
    app.setStyleSheet(build_qss(p))
    return p
