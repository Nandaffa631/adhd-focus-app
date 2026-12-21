# widgets.py - widget custom v2 (semua digambar pakai QPainter, tanpa aset eksternal)
import datetime

from PyQt5.QtCore import (Qt, QEvent, QPointF, QRectF, QSize, QPropertyAnimation,
                          QVariantAnimation, QEasingCurve, QTimer, pyqtSignal, pyqtProperty)
from PyQt5.QtGui import (QColor, QPainter, QPainterPath, QPen, QBrush, QFont, QFontDatabase, QFontMetrics,
                         QConicalGradient, QLinearGradient, QRadialGradient)
from PyQt5.QtWidgets import (QApplication, QWidget, QFrame, QLabel, QVBoxLayout, QHBoxLayout, QPushButton,
                             QGraphicsDropShadowEffect, QGraphicsOpacityEffect, QSizePolicy)

import theme


def color_alpha(hex_str, alpha: int) -> QColor:
    c = QColor(hex_str)
    c.setAlpha(max(0, min(255, int(alpha))))
    return c


def fade_in(widget, ms=250):
    """Fade in lewat opacity effect; effect dilepas setelah selesai biar render tetap murah."""
    eff = QGraphicsOpacityEffect(widget)
    eff.setOpacity(0.0)
    widget.setGraphicsEffect(eff)
    anim = QPropertyAnimation(eff, b"opacity", widget)
    anim.setDuration(ms)
    anim.setStartValue(0.0)
    anim.setEndValue(1.0)
    anim.setEasingCurve(QEasingCurve.OutCubic)

    def done():
        try:
            if widget.graphicsEffect() is eff:
                widget.setGraphicsEffect(None)
        except RuntimeError:
            pass
    anim.finished.connect(done)
    widget._fade_anim = anim
    anim.start()
    return anim


_family_cache = {}


def _ui_family():
    """Keluarga font pertama dari FONT_STACK yang beneran terpasang."""
    if "f" not in _family_cache:
        have = set(QFontDatabase().families())
        fam = QApplication.font().family()
        for name in theme.FONT_STACK.split(","):
            name = name.strip().strip("'")
            if name in have:
                fam = name
                break
        _family_cache["f"] = fam
    return _family_cache["f"]


def _ui_font(size_px, weight=QFont.Normal, spacing=0.0):
    f = QFont(_ui_family())
    f.setPixelSize(int(size_px))
    f.setWeight(weight)
    if spacing:
        f.setLetterSpacing(QFont.AbsoluteSpacing, spacing)
    return f


# ----------------------------------------------------------------------------
class ProgressRing(QWidget):
    def __init__(self, parent=None, thickness=14):
        super().__init__(parent)
        self._thickness = thickness
        self._value = 0.0
        self._big = ""
        self._small = ""
        self._colors = None  # override (track, c1, c2, text, text_dim)
        self._anim = QPropertyAnimation(self, b"value", self)
        self._anim.setDuration(400)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Preferred)
        self.setMinimumSize(120, 120)

    def sizeHint(self):
        return QSize(280, 280)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, w):
        return w

    # property supaya bisa dianimasikan
    def _get_value(self):
        return self._value

    def _set_value(self, v):
        self._value = max(0.0, min(1.0, float(v)))
        self.update()

    value = pyqtProperty(float, _get_value, _set_value)

    def set_progress(self, value: float, animate=True):
        value = max(0.0, min(1.0, float(value)))
        self._anim.stop()
        if animate and self.isVisible() and abs(value - self._value) > 0.0005:
            self._anim.setStartValue(self._value)
            self._anim.setEndValue(value)
            self._anim.start()
        else:
            self._set_value(value)

    def set_center_text(self, big: str, small: str = ""):
        self._big, self._small = big, small
        self.update()

    def set_colors(self, track, c1, c2, text, text_dim):
        self._colors = (track, c1, c2, text, text_dim)
        self.update()

    def paintEvent(self, _):
        pal = theme.current()
        track, c1, c2, tcol, tdim = self._colors or (
            pal["border"], pal["accent"], pal["accent_2"], pal["text"], pal["text_dim"])
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
        side = min(self.width(), self.height())
        th = max(6.0, self._thickness * side / 280.0 + self._thickness * 0.3) if side < 280 \
            else float(self._thickness)
        margin = th / 2 + side * 0.04
        rect = QRectF((self.width() - side) / 2 + margin, (self.height() - side) / 2 + margin,
                      side - 2 * margin, side - 2 * margin)
        center = rect.center()

        # soft inner disc biar ring terasa "mengambang"
        disc = QRadialGradient(center, rect.width() / 2)
        disc.setColorAt(0.0, color_alpha(c1, 0))
        disc.setColorAt(0.85, color_alpha(c1, 0))
        disc.setColorAt(1.0, color_alpha(c1, 22))
        p.setPen(Qt.NoPen)
        p.setBrush(disc)
        p.drawEllipse(rect)

        # track
        pen = QPen(color_alpha(track, 255), th)
        pen.setCapStyle(Qt.RoundCap)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(rect)

        v = self._value
        if v > 0.001:
            span = int(-v * 360 * 16)
            # seam gradien ditaruh di ujung arc (bukan di awal) biar cap awal gak berwarna aneh
            seam = 90 - v * 360
            vv = max(v, 0.02)
            grad = QConicalGradient(center, seam)
            grad.setColorAt(0.0, QColor(c2))
            grad.setColorAt(min(vv, 0.999), QColor(c1))
            grad.setColorAt(1.0, QColor(c2))
            # glow: 3 lapis arc makin lebar, makin transparan
            for extra, a in ((th * 1.9, 14), (th * 1.45, 26), (th * 1.15, 40)):
                c = QConicalGradient(center, seam)
                c.setColorAt(0.0, color_alpha(c2, a))
                c.setColorAt(min(vv, 0.999), color_alpha(c1, a))
                c.setColorAt(1.0, color_alpha(c2, a))
                gp = QPen(QBrush(c), extra)
                gp.setCapStyle(Qt.RoundCap)
                p.setPen(gp)
                p.drawArc(rect, 90 * 16, span)
            ap = QPen(QBrush(grad), th)
            ap.setCapStyle(Qt.RoundCap)
            p.setPen(ap)
            p.drawArc(rect, 90 * 16, span)

            # highlight kecil di ujung arc
            import math
            ang = math.radians(90 - v * 360)
            r = rect.width() / 2
            ex = center.x() + r * math.cos(ang)
            ey = center.y() - r * math.sin(ang)
            p.setPen(Qt.NoPen)
            p.setBrush(color_alpha("#ffffff", 150))
            p.drawEllipse(QPointF(ex, ey), th * 0.16, th * 0.16)

        # teks tengah
        inner = rect.width() - 2 * th
        if self._big:
            f = _ui_font(max(14, inner * 0.27), QFont.DemiBold, 0.0)
            f.setStyleStrategy(QFont.PreferAntialias)
            fm = QFontMetrics(f)
            while fm.horizontalAdvance(self._big) > inner * 0.88 and f.pixelSize() > 10:
                f.setPixelSize(f.pixelSize() - 2)
                fm = QFontMetrics(f)
            p.setFont(f)
            p.setPen(QColor(tcol))
            off = inner * 0.06 if self._small else 0
            br = QRectF(rect.left(), center.y() - fm.height() / 2 - off, rect.width(), fm.height())
            p.drawText(br, Qt.AlignCenter, self._big)
            if self._small:
                f2 = _ui_font(max(10, inner * 0.075), QFont.Medium, 0.4)
                p.setFont(f2)
                p.setPen(QColor(tdim))
                fm2 = QFontMetrics(f2)
                sr = QRectF(rect.left(), center.y() + fm.height() / 2 - off + 2,
                            rect.width(), fm2.height() + 2)
                p.drawText(sr, Qt.AlignHCenter | Qt.AlignTop, self._small)
        p.end()


# ----------------------------------------------------------------------------
class Toast(QWidget):
    _KIND = {"info": "accent", "success": "success", "warning": "warning", "danger": "danger"}

    def __init__(self, parent, text, kind="info", ms=2600):
        super().__init__(parent)
        self._text = text
        self._kind = kind if kind in self._KIND else "info"
        self._t = 0.0          # 0..1 progres animasi masuk/keluar
        self._ms = ms
        self._closing = False
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        f = _ui_font(14, QFont.Medium)
        self._font = f
        fm = QFontMetrics(f)
        w = min(max(160, fm.horizontalAdvance(text) + 68), max(200, parent.width() - 40))
        self.resize(w, 46)
        sh = QGraphicsDropShadowEffect(self)
        sh.setBlurRadius(28)
        sh.setOffset(0, 6)
        sh.setColor(QColor(0, 0, 0, 110))
        self.setGraphicsEffect(sh)
        self._anim = QVariantAnimation(self)
        self._anim.valueChanged.connect(self._on_t)
        self._anim.finished.connect(self._on_anim_done)
        parent.installEventFilter(self)

    @staticmethod
    def show_message(parent, text, kind="info", ms=2600):
        if parent is None:
            return None
        parent = parent.window() if parent.window() is not None else parent
        t = Toast(parent, str(text), kind, ms)
        t.show()
        t.raise_()
        Toast._relayout(parent)
        t._start_in()
        return t

    @staticmethod
    def _live(parent):
        return [c for c in parent.findChildren(Toast, options=Qt.FindDirectChildrenOnly)
                if not c._closing or c._t > 0.01]

    @staticmethod
    def _relayout(parent):
        toasts = Toast._live(parent)
        y = parent.height() - 36
        for t in reversed(toasts):
            y -= t.height()
            t._base = QPointF((parent.width() - t.width()) / 2, y)
            t._place()
            y -= 10

    def _place(self):
        base = getattr(self, "_base", QPointF(0, 0))
        slide = (1.0 - self._t) * 16
        self.move(int(base.x()), int(base.y() + slide))

    def eventFilter(self, obj, ev):
        if ev.type() == QEvent.Resize and obj is self.parent():
            Toast._relayout(obj)
        return False

    def _start_in(self):
        self._anim.stop()
        self._anim.setDuration(260)
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self._anim.start()
        QTimer.singleShot(self._ms, self._start_out)

    def _start_out(self):
        if self._closing:
            return
        self._closing = True
        self._anim.stop()
        self._anim.setDuration(220)
        self._anim.setStartValue(self._t)
        self._anim.setEndValue(0.0)
        self._anim.setEasingCurve(QEasingCurve.InCubic)
        self._anim.start()

    def _on_t(self, v):
        self._t = float(v)
        self._place()
        self.update()

    def _on_anim_done(self):
        if self._closing:
            par = self.parent()
            self.hide()
            self.deleteLater()
            if par is not None:
                QTimer.singleShot(0, lambda: Toast._relayout(par))

    def paintEvent(self, _):
        pal = theme.current()
        col = pal[self._KIND[self._kind]]
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
        p.setOpacity(max(0.0, min(1.0, self._t)))
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        path = QPainterPath()
        path.addRoundedRect(r, r.height() / 2, r.height() / 2)
        p.fillPath(path, QColor(pal["surface_hi"]))
        # tint tipis dari warna kind
        p.fillPath(path, color_alpha(col, 22))
        p.setPen(QPen(color_alpha(col, 120), 1.2))
        p.drawPath(path)
        # dot dengan halo
        cy = r.center().y()
        p.setPen(Qt.NoPen)
        p.setBrush(color_alpha(col, 55))
        p.drawEllipse(QPointF(24, cy), 9, 9)
        p.setBrush(QColor(col))
        p.drawEllipse(QPointF(24, cy), 4.5, 4.5)
        p.setFont(self._font)
        p.setPen(QColor(pal["text"]))
        fm = QFontMetrics(self._font)
        txt = fm.elidedText(self._text, Qt.ElideRight, self.width() - 62)
        p.drawText(QRectF(42, 0, self.width() - 56, self.height()), Qt.AlignVCenter | Qt.AlignLeft, txt)
        p.end()


# ----------------------------------------------------------------------------
class StatTile(QFrame):
    def __init__(self, label: str, value: str = "0", sub: str = "", parent=None):
        super().__init__(parent)
        self.setObjectName("Card")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 14, 16, 14)
        lay.setSpacing(2)
        self._k = QLabel(label.upper())
        self._k.setObjectName("Kicker")
        self._v = QLabel(value)
        self._v.setStyleSheet("font-size: 28px; font-weight: 700;")
        self._s = QLabel(sub)
        self._s.setObjectName("Muted")
        self._s.setVisible(bool(sub))
        lay.addWidget(self._k)
        lay.addWidget(self._v)
        lay.addWidget(self._s)

    def set_value(self, value: str, sub: str = None):
        self._v.setText(str(value))
        if sub is not None:
            self._s.setText(sub)
            self._s.setVisible(bool(sub))


# ----------------------------------------------------------------------------
class PointsBadge(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._shown = 0.0
        self._target = 0
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(600)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self._anim.valueChanged.connect(self._on_v)
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self._font = _ui_font(15, QFont.Bold)
        self._flash = 0.0

    def _text(self):
        return "{:,}".format(int(round(self._shown))).replace(",", ".")

    def sizeHint(self):
        fm = QFontMetrics(self._font)
        w = max(fm.horizontalAdvance(self._text()), fm.horizontalAdvance("0000"))
        return QSize(w + 28 + 34, 38)

    def minimumSizeHint(self):
        return self.sizeHint()

    def set_points(self, value: int, animate=True):
        value = int(value)
        self._anim.stop()
        if animate and self.isVisible() and value != self._target:
            self._anim.setStartValue(float(self._shown))
            self._anim.setEndValue(float(value))
            self._flash = 1.0 if value > self._target else -1.0
            self._target = value
            self._anim.start()
        else:
            self._target = value
            self._shown = float(value)
            self._flash = 0.0
            self.updateGeometry()
            self.update()

    def _on_v(self, v):
        self._shown = float(v)
        if abs(self._shown - self._target) < 0.5:
            self._flash = 0.0
        self.updateGeometry()
        self.update()

    def paintEvent(self, _):
        pal = theme.current()
        gold = pal["gold"]
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        path = QPainterPath()
        path.addRoundedRect(r, r.height() / 2, r.height() / 2)
        p.fillPath(path, QColor(pal["surface_hi"]))
        p.fillPath(path, color_alpha(gold, 20))
        edge = color_alpha(gold, 90)
        if self._flash:
            edge = color_alpha(pal["success"] if self._flash > 0 else pal["danger"], 170)
        p.setPen(QPen(edge, 1.2))
        p.drawPath(path)
        # koin
        c = QPointF(r.left() + 19, r.center().y())
        rad = 9.5
        g = QRadialGradient(QPointF(c.x() - 3, c.y() - 3), rad * 1.6)
        g.setColorAt(0, QColor("#fff3b0"))
        g.setColorAt(0.5, QColor(gold))
        g.setColorAt(1, QColor(gold).darker(150))
        p.setPen(Qt.NoPen)
        p.setBrush(color_alpha(gold, 50))
        p.drawEllipse(c, rad + 3, rad + 3)
        p.setBrush(g)
        p.drawEllipse(c, rad, rad)
        p.setPen(QPen(color_alpha("#ffffff", 120), 1))
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(c, rad - 3, rad - 3)
        p.setFont(self._font)
        p.setPen(QColor(pal["text"]))
        p.drawText(QRectF(c.x() + rad + 8, 0, r.width() - 40, self.height()),
                   Qt.AlignVCenter | Qt.AlignLeft, self._text())
        p.end()


# ----------------------------------------------------------------------------
class WeekBars(QWidget):
    _LABELS = ["Sn", "Sl", "Rb", "Km", "Jm", "Sb", "Mg"]  # Senin..Minggu

    def __init__(self, parent=None):
        super().__init__(parent)
        self._values = [0] * 7
        self._show = [0.0] * 7
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(500)
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self._anim.valueChanged.connect(self._on_t)
        self._from = [0.0] * 7
        self.setMinimumHeight(84)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)

    def sizeHint(self):
        return QSize(220, 84)

    def set_values(self, values):
        vals = [max(0, int(v)) for v in list(values)[-7:]]
        vals = [0] * (7 - len(vals)) + vals
        self._values = vals
        self._from = list(self._show)
        self._anim.stop()
        if self.isVisible():
            self._anim.start()
        else:
            self._show = [float(v) for v in vals]
            self.update()

    def _on_t(self, t):
        self._show = [a + (b - a) * float(t) for a, b in zip(self._from, self._values)]
        self.update()

    def paintEvent(self, _):
        pal = theme.current()
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
        w, h = self.width(), self.height()
        label_h = 18
        top = 6
        chart_h = h - label_h - top
        slot = w / 7.0
        bw = max(8.0, min(26.0, slot * 0.5))
        mx = max(max(self._values), 30)
        today = datetime.date.today()
        f = _ui_font(11, QFont.Medium)
        p.setFont(f)
        for i in range(7):
            day = today - datetime.timedelta(days=6 - i)
            is_today = (i == 6)
            cx = slot * i + slot / 2
            frac = min(1.0, self._show[i] / mx)
            empty = self._values[i] <= 0
            bh = 2.0 if empty else max(bw * 0.5, frac * chart_h)
            rect = QRectF(cx - bw / 2, top + chart_h - bh, bw, bh)
            if self._values[i] <= 0:
                p.setPen(Qt.NoPen)
                p.setBrush(color_alpha(pal["border"], 255))
            elif is_today:
                g = QLinearGradient(rect.topLeft(), rect.bottomLeft())
                g.setColorAt(0, QColor(pal["accent_2"]))
                g.setColorAt(1, QColor(pal["accent"]))
                p.setPen(Qt.NoPen)
                p.setBrush(g)
            else:
                p.setPen(Qt.NoPen)
                p.setBrush(color_alpha(pal["accent"], 110))
            p.drawRoundedRect(rect, 1.0 if empty else bw / 2.4, 1.0 if empty else bw / 2.4)
            p.setPen(QColor(pal["text"] if is_today else pal["text_faint"]))
            p.drawText(QRectF(cx - slot / 2, h - label_h, slot, label_h), Qt.AlignCenter,
                       self._LABELS[day.weekday()])
        p.end()

    def event(self, e):
        if e.type() == QEvent.ToolTip:
            return False
        return super().event(e)


# ----------------------------------------------------------------------------
class ConfirmOverlay(QWidget):
    accepted = pyqtSignal()
    rejected = pyqtSignal()

    def __init__(self, parent, title, text, ok_text="Ya", cancel_text="Batal", danger=False):
        super().__init__(parent)
        self._done = False
        self._danger = danger
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAttribute(Qt.WA_NoSystemBackground, True)

        self._card = QFrame(self)
        self._card.setObjectName("Card")
        self._card.setFixedWidth(400)
        sh = QGraphicsDropShadowEffect(self._card)
        sh.setBlurRadius(48)
        sh.setOffset(0, 12)
        sh.setColor(QColor(0, 0, 0, 150))
        self._card.setGraphicsEffect(sh)
        lay = QVBoxLayout(self._card)
        lay.setContentsMargins(28, 26, 28, 24)
        lay.setSpacing(8)
        t = QLabel(title)
        t.setObjectName("H1")
        t.setStyleSheet("font-size: 20px;")
        t.setWordWrap(True)
        b = QLabel(text)
        b.setObjectName("Muted")
        b.setStyleSheet("font-size: 14px;")
        b.setWordWrap(True)
        lay.addWidget(t)
        lay.addWidget(b)
        lay.addSpacing(14)
        row = QHBoxLayout()
        row.setSpacing(10)
        self._cancel = QPushButton(cancel_text)
        self._cancel.setObjectName("Ghost")
        self._ok = QPushButton(ok_text)
        self._ok.setObjectName("Danger" if danger else "Primary")
        if not danger:
            self._ok.setStyleSheet("font-size: 14px; padding: 10px 22px; border-radius: 12px;")
        else:
            self._ok.setStyleSheet("padding: 10px 22px; border-radius: 12px;")
        self._cancel.setStyleSheet("padding: 10px 22px; border-radius: 12px;")
        for btn in (self._cancel, self._ok):
            btn.setCursor(Qt.PointingHandCursor)
            btn.setFocusPolicy(Qt.NoFocus)
        row.addStretch(1)
        row.addWidget(self._cancel)
        row.addWidget(self._ok)
        lay.addLayout(row)
        self._cancel.clicked.connect(self._reject)
        self._ok.clicked.connect(self._accept)

        parent.installEventFilter(self)
        self._fit()
        self.show()
        self.raise_()
        self.setFocus()
        fade_in(self, 200)

    @staticmethod
    def ask(parent, title, text, ok_text="Ya", cancel_text="Batal", danger=False,
            on_ok=None, on_cancel=None):
        parent = parent.window() if parent is not None and parent.window() is not None else parent
        ov = ConfirmOverlay(parent, title, text, ok_text, cancel_text, danger)
        if on_ok:
            ov.accepted.connect(on_ok)
        if on_cancel:
            ov.rejected.connect(on_cancel)
        return ov

    def _fit(self):
        par = self.parentWidget()
        if par is not None:
            self.setGeometry(par.rect())
        self._card.adjustSize()
        self._card.move((self.width() - self._card.width()) // 2,
                        (self.height() - self._card.height()) // 2 - 10)

    def eventFilter(self, obj, ev):
        if obj is self.parentWidget() and ev.type() in (QEvent.Resize, QEvent.Show):
            self._fit()
            self.raise_()
        return False

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._fit()

    def _finish(self, ok):
        if self._done:
            return
        self._done = True
        par = self.parentWidget()
        if par is not None:
            par.removeEventFilter(self)
        self.hide()
        self.deleteLater()
        (self.accepted if ok else self.rejected).emit()

    def _accept(self):
        self._finish(True)

    def _reject(self):
        self._finish(False)

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self._reject()
        elif e.key() in (Qt.Key_Return, Qt.Key_Enter):
            # aksi berbahaya: Enter = batal, harus diklik biar gak kepencet
            (self._reject if self._danger else self._accept)()
        else:
            e.accept()  # modal: jangan bocor ke window di bawah

    def mousePressEvent(self, e):
        e.accept()

    def mouseReleaseEvent(self, e):
        e.accept()

    def paintEvent(self, _):
        p = QPainter(self)
        pal = theme.current()
        dark = QColor(pal["bg"]).lightness() < 128
        p.fillRect(self.rect(), QColor(0, 0, 0, 150) if dark else QColor(20, 24, 40, 110))
        p.end()
