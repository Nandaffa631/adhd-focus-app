"""Layar fokus layar-penuh ala "screensaver" untuk Fokus v2.

Semua visual dilukis dengan QPainter (tanpa aset eksternal). Animasi berbasis waktu
(QElapsedTimer), bukan hitungan frame, jadi tetap halus walau frame sesekali telat.
Modul ini sengaja mandiri: tidak mengimpor theme.py / widgets.py.
"""
import math
import random

from PyQt5.QtCore import (Qt, QTimer, QElapsedTimer, QPointF, QRectF, QLineF, QEvent,
                          QSize, QRect, pyqtSignal)
from PyQt5.QtGui import (QPainter, QColor, QPixmap, QImage, QLinearGradient,
                         QRadialGradient, QConicalGradient, QPen, QBrush, QFont,
                         QFontMetrics, QFontMetricsF, QFontDatabase, QPainterPath,
                         QGuiApplication, QPolygonF)
from PyQt5.QtWidgets import (QWidget, QFrame, QLabel, QPushButton, QHBoxLayout,
                             QVBoxLayout, QGraphicsOpacityEffect, QApplication, QAbstractButton)

try:
    from glass import LiquidGlass
except Exception:       # glass.py hilang: bar jadi pill polos
    LiquidGlass = None

SCENES = [("aurora", "Aurora"), ("stars", "Bintang"), ("breath", "Napas"),
          ("rain", "Hujan"), ("waves", "Ombak"), ("minimal", "Minimal")]

QUOTES = [
    "Satu langkah kecil dulu.",
    "Gak harus sempurna, yang penting jalan.",
    "Fokus sebentar aja, kamu pasti bisa.",
    "Pelan-pelan juga maju kok.",
    "Mulai aja dulu, rapihinnya nanti.",
    "Satu hal, satu waktu.",
    "Kamu udah sampai sejauh ini. Lanjut.",
    "Tarik napas. Balik ke tugas.",
    "Distraksi boleh lewat, kamu tetap di sini.",
    "Progres kecil tetap progres.",
    "Hari ini cukup satu hal yang selesai.",
    "Otakmu lagi ngebut, arahkan pelan-pelan.",
    "Kerjain 5 menit pertama, sisanya ngikut.",
    "Kamu gak lagi telat, kamu lagi mulai.",
    "Tenang. Satu tab, satu tugas.",
    "Bangga sama usahamu, bukan cuma hasilnya.",
]

_FONT_PREFS = ["Segoe UI Variable Display", "Segoe UI Light", "Segoe UI", "Inter",
               "Ubuntu", "Noto Sans", "Cantarell"]


# --------------------------------------------------------------------------- helpers
def _clamp(x, lo=0.0, hi=1.0):
    return lo if x < lo else hi if x > hi else x


def _lerp(a, b, k):
    return a + (b - a) * k


def _smooth(x):
    x = _clamp(x)
    return x * x * (3 - 2 * x)


def _out_back(x, s=1.6):
    x = _clamp(x) - 1
    return 1 + (s + 1) * x ** 3 + s * x ** 2


def _col(rgb, a=255):
    return QColor(int(rgb[0]), int(rgb[1]), int(rgb[2]), int(_clamp(a, 0, 255)))


def _mix(c1, c2, k):
    return (_lerp(c1[0], c2[0], k), _lerp(c1[1], c2[1], k), _lerp(c1[2], c2[2], k))


def _pick_family():
    try:
        have = set(QFontDatabase().families())
    except Exception:
        have = set()
    for f in _FONT_PREFS:
        if f in have:
            return f
    return QFont().family()


def _glow_sprite(size, rgb, peak):
    """Titik cahaya lembut; dipakai ulang dengan drawPixmap (jauh lebih murah dari gradient)."""
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    g = QRadialGradient(size / 2, size / 2, size / 2)
    g.setColorAt(0.0, _col(rgb, peak))
    g.setColorAt(0.25, _col(rgb, peak * 0.55))
    g.setColorAt(0.6, _col(rgb, peak * 0.14))
    g.setColorAt(1.0, _col(rgb, 0))
    p.setPen(Qt.NoPen)
    p.setBrush(QBrush(g))
    p.drawEllipse(QRectF(0, 0, size, size))
    p.end()
    return pm


_GRAIN = None


def _grain_tile():
    """Noise sangat halus untuk memecah banding pada gradient gelap."""
    global _GRAIN
    if _GRAIN is None:
        rng = random.Random(7)
        img = QImage(160, 160, QImage.Format_ARGB32)
        for y in range(160):
            for x in range(160):
                v = rng.randint(0, 255)
                img.setPixel(x, y, (rng.randint(0, 9) << 24) | (v << 16) | (v << 8) | v)
        _GRAIN = QPixmap.fromImage(img)
    return _GRAIN


# --------------------------------------------------------------------------- scenes
class _Scene:
    accent = ((139, 92, 246), (34, 211, 238))
    hud_dim = 1.0
    vignette = 0.75
    grain = 1.0
    text_shadow = 1.0

    def __init__(self, seed=1):
        self.rng = random.Random(seed)
        self.w = self.h = 0
        self.u = 1.0
        self.bg = None

    def resize(self, w, h):
        self.w, self.h, self.u = w, h, max(h, 1) / 1080.0
        self.bg = self._make_bg()
        self.build()

    def _make_bg(self):
        return None

    def build(self):
        pass

    def label(self, t):
        return ""

    def paint(self, p, t, c):
        pass

    def _lin_bg(self, stops):
        pm = QPixmap(self.w, self.h)
        q = QPainter(pm)
        g = QLinearGradient(0, 0, 0, self.h)
        for pos, rgb in stops:
            g.setColorAt(pos, _col(rgb))
        q.fillRect(0, 0, self.w, self.h, QBrush(g))
        self._bg_extra(q)
        q.end()
        return pm

    def _bg_extra(self, q):
        pass


class _Aurora(_Scene):
    accent = ((167, 139, 250), (34, 211, 238))
    # (rgb, x, y, amp x, amp y, freq x, freq y, phase, radius, stretch)
    BLOBS = [
        ((139, 92, 246), .30, .40, .22, .15, .11, .08, 0.0, .40, 1.0),
        ((34, 211, 238), .70, .36, .20, .18, .08, .12, 1.7, .36, 1.2),
        ((236, 72, 153), .50, .66, .26, .12, .10, .07, 3.1, .34, 0.8),
        ((59, 130, 246), .18, .70, .15, .14, .07, .10, 4.4, .38, 1.1),
        ((16, 185, 129), .82, .68, .16, .10, .12, .09, 5.5, .28, 0.9),
    ]

    def build(self):
        self.bw, self.bh = max(2, self.w // 6), max(2, self.h // 6)
        self.buf = QImage(self.bw, self.bh, QImage.Format_RGB32)
        rng = random.Random(11)
        self.stars = [(rng.random(), rng.random() * 0.8, rng.uniform(0.6, 1.6), rng.uniform(0, 6.28),
                       rng.uniform(0.3, 1.0)) for _ in range(90)]

    def paint(self, p, t, c):
        q = QPainter(self.buf)
        q.setRenderHint(QPainter.Antialiasing)
        g = QLinearGradient(0, 0, 0, self.bh)
        g.setColorAt(0, QColor(4, 5, 14))
        g.setColorAt(1, QColor(10, 7, 22))
        q.fillRect(0, 0, self.bw, self.bh, QBrush(g))
        q.setCompositionMode(QPainter.CompositionMode_Plus)
        q.setPen(Qt.NoPen)
        for i, (rgb, bx, by, ax, ay, fx, fy, ph, rad, st) in enumerate(self.BLOBS):
            x = (bx + ax * math.sin(t * fx + ph)) * self.bw
            y = (by + ay * math.sin(t * fy + ph * 1.3 + 1.0)) * self.bh
            R = rad * self.bw
            a = 118 + 30 * math.sin(t * 0.23 + ph * 2)
            q.save()
            q.translate(x, y)
            q.rotate(math.degrees(math.sin(t * 0.05 + ph) * 0.7))
            q.scale(1.7 * st, 0.62)
            gr = QRadialGradient(0, 0, R)
            gr.setColorAt(0.0, _col(rgb, a))
            gr.setColorAt(0.45, _col(rgb, a * 0.42))
            gr.setColorAt(1.0, _col(rgb, 0))
            q.setBrush(QBrush(gr))
            q.drawEllipse(QPointF(0, 0), R, R)
            q.restore()
        q.end()
        p.drawImage(QRectF(0, 0, self.w, self.h), self.buf)
        # bintang halus
        p.setPen(Qt.NoPen)
        u = self.u
        for sx, sy, sz, ph, br in self.stars:
            a = (0.35 + 0.35 * math.sin(t * 0.9 + ph)) * br
            p.setBrush(_col((220, 230, 255), 255 * a))
            p.drawEllipse(QPointF(sx * self.w, sy * self.h), sz * u, sz * u)


class _Stars(_Scene):
    accent = ((129, 160, 255), (196, 168, 255))
    vignette = 0.9

    def _make_bg(self):
        return self._lin_bg([(0, (3, 4, 12)), (0.55, (8, 11, 32)), (1, (22, 20, 60))])

    def _bg_extra(self, q):
        q.setPen(Qt.NoPen)
        g = QRadialGradient(self.w * 0.5, self.h * 1.08, self.h * 0.75)
        g.setColorAt(0, QColor(110, 90, 220, 90))
        g.setColorAt(1, QColor(110, 90, 220, 0))
        q.setBrush(QBrush(g))
        q.drawRect(0, 0, self.w, self.h)
        g2 = QRadialGradient(self.w * 0.18, self.h * 0.25, self.h * 0.55)
        g2.setColorAt(0, QColor(70, 110, 220, 38))
        g2.setColorAt(1, QColor(70, 110, 220, 0))
        q.setBrush(QBrush(g2))
        q.drawRect(0, 0, self.w, self.h)

    def build(self):
        rng = self.rng
        self.sprite = _glow_sprite(64, (190, 205, 255), 255)
        self.stars = []
        for layer, n in ((0.3, 110), (0.6, 70), (1.0, 34)):
            for _ in range(n):
                tint = rng.choice([(255, 255, 255), (200, 220, 255), (255, 235, 210), (220, 205, 255)])
                self.stars.append((rng.random() * self.w, rng.random() * self.h, layer,
                                   rng.uniform(0, 6.28), rng.uniform(0.6, 2.2), tint))
        self.shoot = None
        self.next_shoot = 4.0

    def paint(self, p, t, c):
        p.drawPixmap(0, 0, self.bg)
        u, w, h = self.u, self.w, self.h
        p.setPen(Qt.NoPen)
        for x, y, z, ph, fr, tint in self.stars:
            px = (x + t * (3 + 12 * z) * u) % w
            tw = 0.5 + 0.5 * math.sin(t * fr + ph)
            a = (0.35 + 0.65 * tw) * (0.45 + 0.55 * z)
            r = (0.7 + 1.1 * z) * u
            if z >= 1.0:
                s = (26 + 16 * tw) * u
                p.setOpacity(0.55 * a)
                p.drawPixmap(QRectF(px - s / 2, y - s / 2, s, s), self.sprite, QRectF(0, 0, 64, 64))
                p.setOpacity(1)
            p.setBrush(_col(tint, 255 * a))
            p.drawEllipse(QPointF(px, y), r, r)
        self._shooting(p, t)

    def _shooting(self, p, t):
        rng, u = self.rng, self.u
        if self.shoot is None and t >= self.next_shoot:
            ang = math.radians(rng.uniform(20, 38))
            d = 1 if rng.random() < 0.5 else -1
            x0 = rng.uniform(0.15, 0.85) * self.w
            y0 = rng.uniform(0.03, 0.35) * self.h
            self.shoot = (t, x0, y0, d * math.cos(ang), math.sin(ang), rng.uniform(0.18, 0.28) * self.w)
        if self.shoot:
            t0, x0, y0, dx, dy, ln = self.shoot
            k = (t - t0) / 1.1
            if k >= 1:
                self.shoot = None
                self.next_shoot = t + rng.uniform(6, 14)
                return
            head = k * 1.25 * ln * 2.2
            hx, hy = x0 + dx * head, y0 + dy * head
            tail = min(head, ln)
            tx, ty = hx - dx * tail, hy - dy * tail
            fade = math.sin(k * math.pi)
            g = QLinearGradient(tx, ty, hx, hy)
            g.setColorAt(0, QColor(200, 215, 255, 0))
            g.setColorAt(1, QColor(255, 255, 255, int(235 * fade)))
            pen = QPen(QBrush(g), 2.2 * u)
            pen.setCapStyle(Qt.RoundCap)
            p.setPen(pen)
            p.drawLine(QPointF(tx, ty), QPointF(hx, hy))
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(255, 255, 255, int(255 * fade)))
            p.drawEllipse(QPointF(hx, hy), 2.2 * u, 2.2 * u)


class _Breath(_Scene):
    accent = ((110, 200, 255), (180, 150, 255))
    hud_dim = 0.8
    INH, HOLD, EXH = 4.0, 4.0, 6.0

    def _make_bg(self):
        return self._lin_bg([(0, (7, 10, 24)), (1, (18, 12, 40))])

    def _phase(self, t):
        cyc = self.INH + self.HOLD + self.EXH
        s = t % cyc
        if s < self.INH:
            return "in", s / self.INH
        if s < self.INH + self.HOLD:
            return "hold", (s - self.INH) / self.HOLD
        return "out", (s - self.INH - self.HOLD) / self.EXH

    def _scale(self, t):
        ph, k = self._phase(t)
        if ph == "in":
            return _lerp(0.55, 1.0, _smooth(k))
        if ph == "hold":
            return 1.0 + 0.012 * math.sin(k * math.pi * 6)
        return _lerp(1.0, 0.55, _smooth(k))

    def label(self, t):
        return {"in": "tarik napasâ€¦", "hold": "tahanâ€¦", "out": "hembuskanâ€¦"}[self._phase(t)[0]]

    def paint(self, p, t, c):
        p.drawPixmap(0, 0, self.bg)
        u = self.u
        s = self._scale(t)
        ph, k = self._phase(t)
        R0 = 0.2 * self.h
        R = R0 * s
        warm = _smooth((s - 0.55) / 0.45)
        rgb = _mix((150, 120, 255), (90, 200, 255), warm)
        cx, cy = c.x(), c.y()
        p.setPen(Qt.NoPen)
        g = QRadialGradient(cx, cy, R * 2.3)
        g.setColorAt(0, _col(rgb, 55))
        g.setColorAt(0.5, _col(rgb, 18))
        g.setColorAt(1, _col(rgb, 0))
        p.setBrush(QBrush(g))
        p.drawEllipse(c, R * 2.3, R * 2.3)
        # cincin gema yang melebar saat tarik napas / hembus
        for i in range(3):
            kk = ((t / (self.INH + self.HOLD + self.EXH)) * 1.0 + i / 3.0) % 1.0
            rr = R0 * (0.5 + 0.55 * kk)
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(_col(rgb, 60 * (1 - kk)), 1.4 * u))
            p.drawEllipse(c, rr, rr)
        p.setPen(Qt.NoPen)
        g2 = QRadialGradient(cx - R * 0.25, cy - R * 0.3, R * 1.1)
        g2.setColorAt(0, _col(_mix(rgb, (255, 255, 255), 0.55), 85))
        g2.setColorAt(0.6, _col(rgb, 40))
        g2.setColorAt(1, _col(rgb, 14))
        p.setBrush(QBrush(g2))
        p.drawEllipse(c, R, R)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(_col(_mix(rgb, (255, 255, 255), 0.3), 120), 1.6 * u))
        p.drawEllipse(c, R, R)


class _Rain(_Scene):
    accent = ((110, 170, 255), (150, 230, 255))
    WIND = 0.21

    def _make_bg(self):
        return self._lin_bg([(0, (6, 10, 22)), (0.6, (10, 18, 40)), (1, (14, 26, 54))])

    def build(self):
        rng, u = self.rng, self.u
        self.layers = []
        for n, (lo, hi), spd, alpha, wd in ((110, (16, 30), (520, 700), 55, 1.0),
                                            (60, (34, 60), (1050, 1350), 120, 1.6)):
            items = [(rng.random() * (self.w + 300), rng.random() * (self.h + 200),
                      rng.uniform(*spd) * u, rng.uniform(lo, hi) * u) for _ in range(n)]
            self.layers.append((items, alpha, wd))
        cols = [(255, 190, 120), (120, 210, 255), (255, 130, 190), (160, 140, 255), (255, 200, 140)]
        self.bokeh = [(rng.random(), rng.uniform(0.35, 0.95), rng.uniform(40, 120) * u,
                       cols[i % len(cols)], rng.uniform(0, 6.28), rng.uniform(0.2, 0.5),
                       rng.uniform(-6, 6) * u) for i in range(10)]
        self.sprites = {c: _glow_sprite(96, c, 255) for c in cols}

    def paint(self, p, t, c):
        p.drawPixmap(0, 0, self.bg)
        w, h, u = self.w, self.h, self.u
        for fx, fy, rad, col, ph, fr, drift in self.bokeh:
            a = 0.12 + 0.07 * math.sin(t * fr + ph)
            x = fx * w + 20 * math.sin(t * 0.11 + ph) * (1 + abs(drift) / 6)
            y = fy * h + 14 * math.sin(t * 0.09 + ph * 2)
            p.setOpacity(a * 2.2)
            p.drawPixmap(QRectF(x - rad, y - rad, rad * 2, rad * 2), self.sprites[col], QRectF(0, 0, 96, 96))
        p.setOpacity(1)
        for items, alpha, wd in self.layers:
            pen = QPen(QColor(190, 215, 255, alpha), wd * u)
            pen.setCapStyle(Qt.RoundCap)
            p.setPen(pen)
            lines = []
            span = h + 200
            for x0, y0, spd, ln in items:
                y = (y0 + t * spd) % span - 100
                x = (x0 + (t * spd) * self.WIND) % (w + 300) - 150
                lines.append(QLineF(x, y, x - ln * self.WIND, y - ln))
            p.drawLines(lines)


class _Waves(_Scene):
    accent = ((80, 200, 230), (140, 150, 255))
    text_shadow = 2.4
    LAYERS = [(0.75, .024, 0.95, 0.22, (52, 78, 170), 120),
              (0.81, .027, 0.70, -0.34, (38, 88, 158), 150),
              (0.87, .030, 0.52, 0.48, (24, 70, 130), 190),
              (0.93, .033, 0.40, -0.66, (12, 40, 92), 235)]

    def _make_bg(self):
        return self._lin_bg([(0, (9, 12, 34)), (0.5, (21, 28, 70)), (1, (40, 44, 100))])

    def _bg_extra(self, q):
        q.setPen(Qt.NoPen)
        cx, cy = self.w * 0.74, self.h * 0.24
        g = QRadialGradient(cx, cy, self.h * 0.55)
        g.setColorAt(0, QColor(255, 235, 200, 120))
        g.setColorAt(0.25, QColor(200, 190, 255, 50))
        g.setColorAt(1, QColor(150, 150, 255, 0))
        q.setBrush(QBrush(g))
        q.drawRect(0, 0, self.w, self.h)
        r = self.h * 0.045
        g2 = QRadialGradient(cx - r * 0.3, cy - r * 0.3, r * 1.4)
        g2.setColorAt(0, QColor(255, 250, 235, 235))
        g2.setColorAt(1, QColor(235, 225, 255, 200))
        q.setBrush(QBrush(g2))
        q.drawEllipse(QPointF(cx, cy), r, r)

    def paint(self, p, t, c):
        p.drawPixmap(0, 0, self.bg)
        w, h = self.w, self.h
        step = max(8, w // 100)
        for i, (base, amp, wl, sp, rgb, al) in enumerate(self.LAYERS):
            k = 2 * math.pi / (wl * w)
            ph = t * sp
            pts = []
            for x in range(-step, w + 2 * step, step):
                y = h * base + amp * h * (math.sin(x * k + ph) + 0.45 * math.sin(x * k * 2.3 - ph * 1.4 + i))
                pts.append(QPointF(x, y))
            path = QPainterPath(pts[0])
            for pt in pts[1:]:
                path.lineTo(pt)
            fill = QPainterPath(path)
            fill.lineTo(w + step * 2, h + 2)
            fill.lineTo(-step, h + 2)
            fill.closeSubpath()
            g = QLinearGradient(0, h * (base - amp * 2), 0, h)
            g.setColorAt(0, _col(_mix(rgb, (190, 210, 255), 0.22), al))
            g.setColorAt(0.5, _col(rgb, min(255, al + 30)))
            g.setColorAt(1, _col(_mix(rgb, (4, 8, 24), 0.7), 255))
            p.setPen(Qt.NoPen)
            p.setBrush(QBrush(g))
            p.drawPath(fill)
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor(210, 225, 255, 60 + 15 * i), 1.5 * self.u))
            p.drawPath(path)


class _Minimal(_Scene):
    accent = ((150, 150, 175), (205, 205, 225))
    hud_dim = 0.62
    vignette = 0.0
    grain = 0.0

    def paint(self, p, t, c):
        p.fillRect(0, 0, self.w, self.h, QColor(0, 0, 0))


_SCENE_MAP = {"aurora": _Aurora, "stars": _Stars, "breath": _Breath, "rain": _Rain,
              "waves": _Waves, "minimal": _Minimal}


# --------------------------------------------------------------------------- confetti
class _Confetti:
    COLORS = [(139, 92, 246), (34, 211, 238), (236, 72, 153), (250, 204, 21), (52, 211, 153),
              (96, 165, 250), (251, 146, 60), (255, 255, 255)]

    def __init__(self, w, h):
        self.w, self.h, self.u = w, h, h / 1080.0
        self.rng = random.Random()
        self.parts = []
        self.t = 0.0
        self.wave2 = False
        self._burst(0.1, 1.02, 1, 55)
        self._burst(0.9, 1.02, -1, 55)

    def _burst(self, fx, fy, d, n):
        rng, u = self.rng, self.u
        for _ in range(n):
            if len(self.parts) >= 160:
                return
            ang = math.radians(rng.uniform(52, 82))
            sp = rng.uniform(900, 1700) * u
            self.parts.append([fx * self.w, fy * self.h, d * math.cos(ang) * sp, -math.sin(ang) * sp,
                               rng.uniform(0, 360), rng.uniform(-420, 420), rng.uniform(9, 18) * u,
                               rng.choice(self.COLORS), rng.random() < 0.25, rng.uniform(0, 6.28),
                               rng.uniform(4, 9)])

    def update(self, dt):
        self.t += dt
        if not self.wave2 and self.t > 0.7:
            self.wave2 = True
            self._burst(0.5, 1.02, 1, 25)
            self._burst(0.5, 1.02, -1, 25)
        g, u = 1100 * self.u, self.u
        drag = math.exp(-1.3 * dt)
        keep = []
        for q in self.parts:
            q[3] += g * dt
            q[2] *= drag
            q[3] *= math.exp(-0.5 * dt)
            q[0] += q[2] * dt
            q[1] += q[3] * dt
            q[4] += q[5] * dt
            q[9] += q[10] * dt
            if q[1] < self.h + 60 * u:
                keep.append(q)
        self.parts = keep

    def paint(self, p):
        p.setPen(Qt.NoPen)
        for x, y, vx, vy, rot, vr, sz, col, circ, ph, fl in self.parts:
            p.save()
            p.translate(x, y)
            p.rotate(rot)
            p.setBrush(_col(col, 235))
            k = abs(math.cos(ph))
            if circ:
                p.drawEllipse(QPointF(0, 0), sz * 0.4, sz * 0.4)
            else:
                p.drawRect(QRectF(-sz / 2, -sz * 0.3 * (0.25 + 0.75 * k), sz, sz * 0.6 * (0.25 + 0.75 * k)))
            p.restore()


# --------------------------------------------------------------------------- widgets
class _Bar(QWidget):
    """Wadah tombol. Kacanya dilukis FocusScreen di bawahnya, jadi widget ini transparan."""

    def paintEvent(self, e):
        pass


class _GlassButton(QAbstractButton):
    """Tombol pill yang dilukis sendiri. Hover = fade pill membulat (bukan kotak QSS),
    tanpa focus rect. Alpha global (auto-hide) di-set FocusScreen lewat ui_alpha."""

    def __init__(self, text, family, danger=False, parent=None):
        super().__init__(parent)
        self._family = family
        self._danger = danger
        self._hover = 0.0
        self._hover_t = 0.0
        self._press = 0.0
        self._scale = 1.0
        self.ui_alpha = 1.0
        self._font = None
        self.setText(text)
        self.setFocusPolicy(Qt.NoFocus)
        self.setCursor(Qt.PointingHandCursor)
        self.setAttribute(Qt.WA_Hover, True)
        self.setAttribute(Qt.WA_NoSystemBackground, True)
        self.setAutoFillBackground(False)

    def set_scale(self, s):
        self._scale = s
        self._font = None
        self.updateGeometry()

    def _f(self):
        if self._font is None:
            f = QFont(self._family)
            f.setPixelSize(max(10, int(round(15 * self._scale))))
            f.setWeight(QFont.Medium)
            f.setHintingPreference(QFont.PreferNoHinting)
            f.setLetterSpacing(QFont.AbsoluteSpacing, 0.15 * self._scale)
            self._font = f
        return self._font

    def setText(self, t):
        super().setText(t)
        self.updateGeometry()
        self.update()

    def sizeHint(self):
        tw = QFontMetricsF(self._f()).horizontalAdvance(self.text())
        return QSize(int(math.ceil(tw + 52 * self._scale)), int(round(44 * self._scale)))

    def minimumSizeHint(self):
        return self.sizeHint()

    def set_hover(self, v, instant=False):
        self._hover_t = v
        if instant:
            self._hover = v
        self.update()

    def enterEvent(self, e):
        self._hover_t = 1.0
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._hover_t = 0.0
        super().leaveEvent(e)

    def advance(self, dt):
        k = 1.0 - math.exp(-dt * 16.0)
        h = self._hover + (self._hover_t - self._hover) * k
        pr = self._press + ((1.0 if self.isDown() else 0.0) - self._press) * (1.0 - math.exp(-dt * 30.0))
        if abs(h - self._hover) > 1e-3 or abs(pr - self._press) > 1e-3:
            self._hover, self._press = h, pr
            self.update()

    def paintEvent(self, e):
        a = self.ui_alpha
        if a <= 0.003:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.TextAntialiasing)
        p.setOpacity(a)
        rect = QRectF(self.rect()).adjusted(1.5, 1.5, -1.5, -1.5)
        rad = rect.height() / 2.0
        hv = _smooth(max(self._hover, 0.0))
        pr = self._press
        if hv > 0.003 or pr > 0.003:
            if self._danger:
                top, bot, rim = (255, 120, 132), (255, 70, 90), (255, 160, 170)
            else:
                top, bot, rim = (255, 255, 255), (235, 240, 255), (255, 255, 255)
            k = hv * (1.0 + 0.55 * pr)
            g = QLinearGradient(rect.topLeft(), rect.bottomLeft())
            g.setColorAt(0.0, _col(top, 58 * k))
            g.setColorAt(1.0, _col(bot, 26 * k))
            p.setPen(Qt.NoPen)
            p.setBrush(QBrush(g))
            p.drawRoundedRect(rect, rad, rad)
            p.setBrush(Qt.NoBrush)
            rg = QLinearGradient(rect.topLeft(), rect.bottomRight())
            rg.setColorAt(0.0, _col(rim, 120 * hv))
            rg.setColorAt(0.5, _col(rim, 22 * hv))
            rg.setColorAt(1.0, _col(rim, 70 * hv))
            p.setPen(QPen(QBrush(rg), 1.0))
            p.drawRoundedRect(rect.adjusted(0.5, 0.5, -0.5, -0.5), rad, rad)
        p.setFont(self._f())
        col = (255, 156, 163) if self._danger else (255, 255, 255)
        tr = QRectF(self.rect())
        p.setPen(QColor(0, 0, 0, 70))
        p.drawText(tr.translated(0, 1.0), Qt.AlignCenter, self.text())
        p.setPen(_col(col, 240))
        p.drawText(tr, Qt.AlignCenter, self.text())
        p.end()


class _Card(QFrame):
    pass


_CARD_QSS = """
QFrame#GiveUpCard {
    background: transparent; border: none; border-radius: 24px;
}
QLabel { background: transparent; }
QLabel#CTitle { color: #f4f5ff; font-size: 26px; font-weight: 600; }
QLabel#CBody { color: rgba(225,228,245,185); font-size: 15px; }
QPushButton { border: none; border-radius: 14px; padding: 13px 24px; font-size: 15px; font-weight: 600; }
QPushButton#Keep { color: #0b0d18;
    background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #a78bfa, stop:1 #22d3ee); }
QPushButton#Keep:hover { background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #c4b5fd, stop:1 #67e8f9); }
QPushButton#Quit { color: #ff9ca3; background: rgba(255,90,100,26); border: 1px solid rgba(255,120,130,70); }
QPushButton#Quit:hover { background: rgba(255,90,100,60); }
"""


class FocusScreen(QWidget):
    paused_toggled = pyqtSignal(bool)
    give_up_confirmed = pyqtSignal()
    left_focus = pyqtSignal()
    finished_closing = pyqtSignal()
    scene_changed = pyqtSignal(str)

    GRACE_MS = 2500
    LEFT_COOLDOWN_MS = 3000

    def __init__(self, task_text="", total_seconds=1500, scene="aurora",
                 show_quotes=True, penalty_points=5):
        super().__init__()
        self._task = (task_text or "").strip()
        self._total = max(1, int(total_seconds))
        self._remaining = self._total
        self._penalty = int(penalty_points)
        self._show_quotes = bool(show_quotes)
        self._paused = False
        self._locked = False
        self._celebrating = False
        self._closing = False
        self._shut = False

        self._scene_id = scene if scene in _SCENE_MAP else "aurora"
        self._scene = _SCENE_MAP[self._scene_id](seed=5)
        self._prev_scene = None
        self._xfade = 1.0

        self._rt = 0.0          # waktu nyata (detik)
        self._st = 0.0          # waktu adegan (melambat saat dijeda)
        self._pause_k = 0.0
        self._last_tick = 0.0
        self._upd_rt = 0.0      # kapan update_time terakhir (untuk interpolasi ring)
        self._last_move_rt = 0.0
        self._last_mouse = None
        self._ui_alpha = 1.0
        self._card_k = 0.0
        self._card_open = False
        self._flash_t0 = None
        self._flash_text = ""
        self._cele_t0 = None
        self._cele_points = 0
        self._confetti = None
        self._last_left_ms = None
        self._reactivating = False

        order = list(range(len(QUOTES)))
        random.shuffle(order)
        self._q_order = order
        self._q_i = 0
        self._q_prev = None
        self._q_t0 = 0.0

        self._family = _pick_family()
        self._fonts_h = -1
        self._vig = None
        self._vig_size = None

        self._wd_t = 0.0
        self._text_cache = {}
        self._wall = QElapsedTimer()
        self._clk = QElapsedTimer()

        self.setWindowTitle("Fokus")
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_OpaquePaintEvent, True)
        self.setAutoFillBackground(False)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setStyleSheet("background: #000;")
        self.resize(1280, 720)

        self._build_controls()

        self._timer = QTimer(self)
        self._timer.setTimerType(Qt.PreciseTimer)
        self._timer.setInterval(33)
        self._timer.timeout.connect(self._tick)

        app = QGuiApplication.instance()
        if app is not None:
            app.applicationStateChanged.connect(self._on_app_state)

    # ------------------------------------------------------------------ controls
    def _build_controls(self):
        self._bar = _Bar(self)
        fam = f"QWidget {{ font-family: '{self._family}'; }}\n"
        self._bar_lay = lay = QHBoxLayout(self._bar)
        lay.setContentsMargins(10, 10, 10, 10)
        lay.setSpacing(2)
        self._btn_pause = _GlassButton("Jeda", self._family)
        self._btn_scene = _GlassButton("Ganti suasana", self._family)
        self._btn_quit = _GlassButton("Menyerah", self._family, danger=True)
        self._btn_pause.setToolTip("Spasi")
        self._btn_scene.setToolTip("S atau panah kanan")
        self._btn_quit.setToolTip("Esc")
        self._btns = (self._btn_pause, self._btn_scene, self._btn_quit)
        for b in self._btns:
            lay.addWidget(b)
        self._btn_pause.clicked.connect(self._user_toggle_pause)
        self._btn_scene.clicked.connect(self._next_scene)
        self._btn_quit.clicked.connect(self._open_card)
        self._glass_bar = None
        self._glass_card = None
        self._bb = None
        self._gframe = 0

        self._card = _Card(self)
        self._card.setObjectName("GiveUpCard")
        self._card.setStyleSheet(fam + _CARD_QSS)
        self._card.setAttribute(Qt.WA_StyledBackground, True)
        cl = QVBoxLayout(self._card)
        cl.setContentsMargins(36, 32, 36, 28)
        cl.setSpacing(10)
        self._c_title = QLabel("Yakin berhenti?")
        self._c_title.setObjectName("CTitle")
        self._c_body = QLabel("")
        self._c_body.setObjectName("CBody")
        self._c_body.setWordWrap(True)
        cl.addWidget(self._c_title)
        cl.addWidget(self._c_body)
        cl.addSpacing(14)
        row = QHBoxLayout()
        row.setSpacing(10)
        self._c_keep = QPushButton("Lanjut Fokus")
        self._c_keep.setObjectName("Keep")
        self._c_quit = QPushButton("Berhenti")
        self._c_quit.setObjectName("Quit")
        for b in (self._c_keep, self._c_quit):
            b.setFocusPolicy(Qt.NoFocus)
            b.setCursor(Qt.PointingHandCursor)
        row.addWidget(self._c_keep, 3)
        row.addWidget(self._c_quit, 2)
        cl.addLayout(row)
        self._c_keep.clicked.connect(self._close_card)
        self._c_quit.clicked.connect(self._confirm_give_up)
        self._card_fx = QGraphicsOpacityEffect(self._card)
        self._card_fx.setOpacity(0.0)
        self._card.setGraphicsEffect(self._card_fx)
        self._card.hide()
        self._refresh_card_text()

    def _refresh_card_text(self):
        self._c_body.setText(
            f"Kalau berhenti sekarang, kamu kehilangan {self._penalty} poin. "
            "Tarik napas dulu, kamu udah sampai sini.")

    def _layout_controls(self):
        w, h = self.width(), self.height()
        s = _clamp(h / 1080.0, 0.85, 1.7)
        for b in self._btns:
            b.set_scale(s)
        m = int(round(10 * s))
        self._bar_lay.setContentsMargins(m, m, m, m)
        self._bar_lay.setSpacing(int(round(2 * s)))
        self._bar_lay.invalidate()
        self._bar_lay.activate()
        sh = self._bar_lay.sizeHint()
        bw, bh = sh.width(), sh.height()
        self._bar.setGeometry(int((w - bw) / 2), int(h - bh - 0.045 * h), bw, bh)
        cw = int(_clamp(w * 0.3, 440, 560))
        self._card.setFixedWidth(cw)
        self._card.adjustSize()
        self._card.move(int((w - self._card.width()) / 2), int((h - self._card.height()) / 2))

    # ------------------------------------------------------------------ public API
    def start(self):
        self._locked = True
        self._wall.start()
        self._clk.start()
        self._last_tick = 0.0
        self._last_move_rt = 0.0
        self._timer.start()
        if QGuiApplication.platformName() == "offscreen":
            self.resize(1920, 1080)
            self.show()
        else:
            self.showFullScreen()
        self._grab_focus()
        QTimer.singleShot(300, self._grab_focus)

    def update_time(self, remaining):
        self._remaining = max(0, int(remaining))
        self._upd_rt = self._rt
        self.update()

    def set_paused(self, paused):
        self._paused = bool(paused)
        self._btn_pause.setText("Lanjut" if self._paused else "Jeda")
        self._layout_controls()
        self._last_move_rt = self._rt
        self.update()

    def flash_penalty(self, pen):
        self._penalty = int(pen)
        self._refresh_card_text()
        self._flash_t0 = self._rt
        self._flash_text = (f"-{int(pen)} poin  Â·  tetap di sini ya" if int(pen) > 0
                            else "Tetap di sini ya")
        self._grab_focus()

    def celebrate(self, points):
        if self._celebrating:
            return
        self._locked = False
        self._celebrating = True
        self._flash_t0 = None
        self._cele_t0 = self._rt
        self._cele_points = int(points)
        self._card_open = False
        self._card.hide()
        self._bar.hide()
        self.setCursor(Qt.ArrowCursor)
        self._paused = False
        self._confetti = _Confetti(max(self.width(), 2), max(self.height(), 2))
        self.update()

    def shutdown(self):
        self._teardown(emit=False)

    def set_scene(self, scene_id):
        if scene_id not in _SCENE_MAP or scene_id == self._scene_id:
            return
        self._prev_scene = self._scene
        self._scene_id = scene_id
        self._scene = _SCENE_MAP[scene_id](seed=5)
        if self.width() > 1:
            self._scene.resize(self.width(), self.height())
        self._xfade = 0.0
        for g in (self._glass_bar, self._glass_card):
            if g is not None:
                g.last = None
        self.update()

    # ------------------------------------------------------------------ lifecycle
    def _teardown(self, emit):
        if self._shut:
            return
        self._shut = True
        self._locked = False
        self._closing = True
        self._timer.stop()
        app = QGuiApplication.instance()
        if app is not None:
            try:
                app.applicationStateChanged.disconnect(self._on_app_state)
            except Exception:
                pass
        try:
            self.unsetCursor()
            if self.isVisible():
                self.setWindowFlag(Qt.WindowStaysOnTopHint, False)
        except Exception:
            pass
        self.close()
        if emit:
            self.finished_closing.emit()

    def closeEvent(self, e):
        saving = getattr(QGuiApplication, "isSavingSession", None)
        if self._locked and not self._closing and saving is not None and saving():
            # Windows shutdown / restart / sign-out: jangan blokir
            self._closing = True
            self._locked = False
            self._timer.stop()
            e.accept()
            return
        if self._locked and not self._closing:
            e.ignore()
            self._open_card()
            return
        e.accept()

    def _grab_focus(self):
        if self._shut:
            return
        try:
            if QGuiApplication.platformName() != "offscreen" and self._locked and not self._celebrating:
                st = self.windowState()
                if (st & Qt.WindowMinimized) or not (st & Qt.WindowFullScreen):
                    self.setWindowState((st & ~Qt.WindowMinimized) | Qt.WindowFullScreen)
                    self.showFullScreen()
            self.raise_()
            self.activateWindow()
            self.setFocus()
        except Exception:
            pass

    # ------------------------------------------------------------------ deactivation
    def _on_app_state(self, state):
        if state != Qt.ApplicationActive:
            self._on_deactivated()

    def event(self, e):
        if e.type() == QEvent.WindowDeactivate:
            self._on_deactivated()
        elif e.type() == QEvent.WindowActivate:
            # balik ke layar fokus: episode "kabur" selesai, keluar lagi = penalti baru
            self._away = False
        return super().event(e)

    def _on_deactivated(self):
        if not self._locked or self._shut or self._celebrating or not self._wall.isValid():
            return
        if self._wall.elapsed() < self.GRACE_MS:
            QTimer.singleShot(200, self._grab_focus)
            return
        now = self._wall.elapsed()
        # satu penalti per kali keluar: kalau Windows nolak re-aktivasi, watchdog
        # jangan motong poin tiap 3 detik selama user di window lain
        if not getattr(self, "_away", False) and (
                self._last_left_ms is None or now - self._last_left_ms >= self.LEFT_COOLDOWN_MS):
            self._last_left_ms = now
            self._away = True
            self.left_focus.emit()
        if not self._reactivating:
            self._reactivating = True
            QTimer.singleShot(150, self._reactivate)

    def _reactivate(self):
        self._reactivating = False
        if self._locked:
            self._grab_focus()

    # ------------------------------------------------------------------ actions
    def _user_toggle_pause(self):
        if self._celebrating:
            return
        self.set_paused(not self._paused)
        self.paused_toggled.emit(self._paused)

    def _next_scene(self):
        ids = [s[0] for s in SCENES]
        nxt = ids[(ids.index(self._scene_id) + 1) % len(ids)] if self._scene_id in ids else ids[0]
        self.set_scene(nxt)
        self.scene_changed.emit(nxt)

    def _open_card(self):
        if self._celebrating or self._shut:
            return
        self._card_open = True
        self._layout_controls()
        self._card.show()
        self._card.raise_()
        self.setCursor(Qt.ArrowCursor)

    def _close_card(self):
        self._card_open = False
        self._last_move_rt = self._rt

    def _confirm_give_up(self):
        self._card_open = False
        self.give_up_confirmed.emit()

    # ------------------------------------------------------------------ input
    def keyPressEvent(self, e):
        k = e.key()
        if self._celebrating:
            if self._rt - (self._cele_t0 or 0) > 0.4:
                self._teardown(emit=True)
            return
        if self._card_open:
            if k == Qt.Key_Escape:
                self._close_card()
            return
        if k == Qt.Key_Space:
            self._user_toggle_pause()
        elif k in (Qt.Key_S, Qt.Key_Right):
            self._next_scene()
        elif k == Qt.Key_Escape:
            self._open_card()
        elif k == Qt.Key_F:
            self._show_quotes = not self._show_quotes
        self._last_move_rt = self._rt

    def mouseMoveEvent(self, e):
        pos = e.pos()
        if self._last_mouse is None or abs(pos.x() - self._last_mouse.x()) + abs(pos.y() - self._last_mouse.y()) > 2:
            self._last_mouse = pos
            self._last_move_rt = self._rt
            if not self._celebrating and self.cursor().shape() == Qt.BlankCursor:
                self.unsetCursor()

    def mousePressEvent(self, e):
        self._last_move_rt = self._rt
        if self._celebrating and self._rt - (self._cele_t0 or 0) > 0.4:
            self._teardown(emit=True)

    def resizeEvent(self, e):
        w, h = max(self.width(), 2), max(self.height(), 2)
        self._scene.resize(w, h)
        if self._prev_scene is not None:
            self._prev_scene.resize(w, h)
        self._vig = None
        self._layout_controls()

    # ------------------------------------------------------------------ animation
    def _tick(self):
        now = self._clk.elapsed() / 1000.0
        dt = _clamp(now - self._last_tick, 0.0, 0.1)
        self._last_tick = now
        self._advance(dt)

    def _advance(self, dt):
        self._rt += dt
        if (self._locked and not self._shut and not self._celebrating and self._wall.isValid()
                and self._wall.elapsed() >= self.GRACE_MS and self._rt - self._wd_t >= 1.0
                and QGuiApplication.platformName() != "offscreen"):
            self._wd_t = self._rt
            if not self.isActiveWindow():
                self._on_deactivated()
        tgt = 1.0 if self._paused else 0.0
        self._pause_k += (tgt - self._pause_k) * min(1.0, dt * 5.0)
        self._st += dt * (1.0 - 0.85 * self._pause_k)
        if self._xfade < 1.0:
            self._xfade = min(1.0, self._xfade + dt / 0.9)
            if self._xfade >= 1.0:
                self._prev_scene = None
        # quote rotation
        if self._rt - self._q_t0 > 45.0:
            self._q_prev = self._q_i
            self._q_i = (self._q_i + 1) % len(QUOTES)
            self._q_t0 = self._rt
        # controls visibility
        idle = self._rt - self._last_move_rt
        want = (idle < 3.0 or self._bar.underMouse() or self._paused) and not self._celebrating
        step = dt * (6.0 if want else 2.5)
        self._ui_alpha = _clamp(self._ui_alpha + (step if want else -step))
        for b in self._btns:
            b.ui_alpha = self._ui_alpha
            b.advance(dt)
        if self._celebrating:
            self._bar.hide()
        elif self._ui_alpha <= 0.01:
            if self._bar.isVisible():
                self._bar.hide()
            if not self._card_open and self.cursor().shape() != Qt.BlankCursor and self.isVisible():
                self.setCursor(Qt.BlankCursor)
        elif not self._bar.isVisible():
            if self._glass_bar is not None:
                self._glass_bar.last = None
            self._bar.show()
        # card
        ck = 1.0 if self._card_open else 0.0
        self._card_k += (ck - self._card_k) * min(1.0, dt * 12.0)
        if abs(ck - self._card_k) < 0.01:
            self._card_k = ck
        self._card_fx.setOpacity(self._card_k)
        if not self._card_open and self._card_k == 0.0 and self._card.isVisible():
            self._card.hide()
        # penalty flash
        if self._flash_t0 is not None and self._rt - self._flash_t0 > 3.2:
            self._flash_t0 = None
        # celebration
        if self._celebrating:
            if self._confetti:
                self._confetti.update(dt)
            if self._rt - self._cele_t0 > 4.0:
                self._teardown(emit=True)
                return
        self.update()

    # ------------------------------------------------------------------ painting
    def _build_fonts(self, h):
        if h == self._fonts_h:
            return
        self._fonts_h = h

        def mk(px, weight, spacing=0.0, italic=False):
            f = QFont(self._family)
            f.setPixelSize(max(8, int(px)))
            f.setWeight(weight)
            f.setItalic(italic)
            f.setHintingPreference(QFont.PreferNoHinting)
            if spacing:
                f.setLetterSpacing(QFont.AbsoluteSpacing, spacing)
            return f

        self._f_clock = mk(0.19 * h, QFont.Light)
        self._f_kicker = mk(0.0145 * h, QFont.DemiBold, 0.0032 * h)
        self._f_task = mk(0.027 * h, QFont.Normal)
        self._f_quote = mk(0.0235 * h, QFont.Light, 0.0, True)
        self._f_label = mk(0.0205 * h, QFont.Light, 0.0015 * h)
        self._f_big = mk(0.085 * h, QFont.Light)
        self._f_med = mk(0.055 * h, QFont.DemiBold)
        self._f_small = mk(0.0215 * h, QFont.Normal, 0.0012 * h)
        fm = QFontMetricsF(self._f_clock)
        self._dig_w = max(fm.horizontalAdvance(str(d)) for d in range(10))
        self._cap_h = QFontMetricsF(self._f_clock).tightBoundingRect("0").height()

    def _vignette(self, w, h):
        if self._vig is None or self._vig_size != (w, h):
            pm = QPixmap(w, h)
            pm.fill(Qt.transparent)
            q = QPainter(pm)
            g = QRadialGradient(w / 2, h / 2, math.hypot(w, h) / 2)
            g.setColorAt(0.0, QColor(0, 0, 0, 0))
            g.setColorAt(0.5, QColor(0, 0, 0, 0))
            g.setColorAt(1.0, QColor(0, 0, 0, 215))
            q.fillRect(0, 0, w, h, QBrush(g))
            q.drawTiledPixmap(0, 0, w, h, _grain_tile())   # grain ikut di-bake: satu blit per frame
            q.end()
            self._vig, self._vig_size = pm, (w, h)
        return self._vig

    def paintEvent(self, e):
        w, h = self.width(), self.height()
        if w < 4 or h < 4:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.TextAntialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        self._build_fonts(h)
        u = h / 1080.0
        st = self._st

        # HUD center with slow drift (anti burn-in, screensaver feel)
        dx = 0.03 * w * (math.sin(st * 2 * math.pi / 210.0) + 0.5 * math.sin(st * 2 * math.pi / 97.0 + 1.3)) / 1.5
        dy = 0.02 * h * (math.sin(st * 2 * math.pi / 160.0 + 0.7) + 0.4 * math.sin(st * 2 * math.pi / 71.0)) / 1.4
        c = QPointF(w / 2 + dx, h * 0.46 + dy)

        want_bar = (not self._celebrating and self._ui_alpha > 0.01 and not self._bar.isHidden())
        want_card = (not self._celebrating and self._card_k > 0.01 and not self._card.isHidden())
        self._gframe += 1
        gb = self._get_glass("bar", self._bar, 0.18) if want_bar and LiquidGlass is not None else None
        gc = self._get_glass("card", self._card, 0.55) if want_card and LiquidGlass is not None else None
        # refraksi cukup di-refresh tiap 2 frame (15 fps); frame lain pakai gambar cache dan
        # scene dilukis langsung (tanpa backbuffer), jadi biaya rata-rata separuh
        fresh = (self._gframe & 1) == 0
        need_bb = any(g is not None and (fresh or g.last is None) for g in (gb, gc))
        bb = self._backbuffer(w, h) if need_bb else None
        if bb is not None:
            q = QPainter(bb)
            q.setRenderHint(QPainter.Antialiasing)
            q.setRenderHint(QPainter.SmoothPixmapTransform)
            self._paint_backdrop(q, w, h, c, st)
            q.end()
            p.drawImage(0, 0, bb)
        else:
            self._paint_backdrop(p, w, h, c, st)
        if want_bar:
            if gb is not None:
                self._paint_glass(p, bb, gb, self._bar, self._ui_alpha)
            else:
                self._paint_plain_pill(p, self._bar.geometry(), self._ui_alpha)
        if self._celebrating:
            self._paint_celebration(p, w, h, c)
        else:
            self._paint_hud(p, w, h, c)

        if self._confetti is not None:
            self._confetti.paint(p)
        self._paint_flash(p, w, h)
        if self._card_k > 0.01:
            p.fillRect(0, 0, w, h, QColor(2, 3, 10, int(170 * self._card_k)))
            if want_card:
                if gc is not None:
                    self._paint_glass(p, bb, gc, self._card, self._card_k)
                else:
                    self._paint_plain_pill(p, self._card.geometry(), self._card_k, 28)
        p.end()

    def _paint_backdrop(self, p, w, h, c, st):
        # scene (with cross-fade from previous one)
        if self._prev_scene is not None and self._xfade < 1.0:
            self._prev_scene.paint(p, st, c)
            p.setOpacity(_smooth(self._xfade))
            self._scene.paint(p, st, c)
            p.setOpacity(1.0)
        else:
            self._scene.paint(p, st, c)
        sc = self._scene
        if sc.vignette > 0:
            p.setOpacity(sc.vignette)
            p.drawPixmap(0, 0, self._vignette(w, h))
            p.setOpacity(1.0)

    def _backbuffer(self, w, h):
        dpr = self.devicePixelRatioF()
        pw, ph = int(round(w * dpr)), int(round(h * dpr))
        if self._bb is None or self._bb.width() != pw or self._bb.height() != ph:
            self._bb = QImage(pw, ph, QImage.Format_RGB32)
            self._bb.setDevicePixelRatio(dpr)
        return self._bb

    def _get_glass(self, kind, widget, tint):
        dpr = min(self.devicePixelRatioF(), 1.5)     # kaca dihitung max 1.5x lalu di-upscale
        gw, gh = widget.width(), widget.height()
        key = (gw, gh, dpr)
        g = self._glass_bar if kind == "bar" else self._glass_card
        if g is None or g.key != key:
            if kind == "bar":
                g = LiquidGlass(gw, gh, gh / 2.0, gh * 0.38, dpr, tint=tint, strength=1.6, lift=0.07, frost=3)
            else:
                g = LiquidGlass(gw, gh, 26, 14, dpr, tint=tint, strength=0.8, lift=0.03)
            g.key = key
            g.last = None
            if kind == "bar":
                self._glass_bar = g
            else:
                self._glass_card = g
        return g

    def _paint_glass(self, p, bb, g, widget, alpha):
        dpr = g.dpr
        if bb is not None and ((self._gframe & 1) == 0 or g.last is None):
            g.last = g.render(bb, widget.x(), widget.y(), self.devicePixelRatioF())
            if g.fast:
                g.last = g.last.copy()      # buffer numpy dipakai ulang tiap render
        if g.last is None:
            return
        p.setOpacity(_clamp(alpha))
        if g.shadow_img is not None:
            m = g.shadow_margin / dpr
            p.drawImage(QPointF(widget.x() - m, widget.y() - m), g.shadow_img)
        p.drawImage(QPointF(widget.x(), widget.y()), g.last)
        p.setOpacity(1.0)
    def _paint_plain_pill(self, p, rect, alpha, radius=None):
        r = QRectF(rect).adjusted(0.5, 0.5, -0.5, -0.5)
        rad = radius if radius else r.height() / 2
        p.setOpacity(_clamp(alpha))
        p.setPen(QPen(QColor(255, 255, 255, 60), 1))
        p.setBrush(QColor(14, 16, 28, 175))
        p.drawRoundedRect(r, rad, rad)
        p.setOpacity(1.0)

    # -- text helpers
    def _text(self, p, s, font, rgb, alpha, cx, base_y, max_w=None, shadow=True):
        if alpha <= 0.003 or not s:
            return
        key = (s, font.key(), int(max_w or 0))
        hit = self._text_cache.get(key)
        if hit is None:
            if len(self._text_cache) > 256:
                self._text_cache.clear()
            s2 = QFontMetrics(font).elidedText(s, Qt.ElideRight, int(max_w)) if max_w else s
            hit = (s2, QFontMetricsF(font).horizontalAdvance(s2))
            self._text_cache[key] = hit
        s, adv = hit
        x = cx - adv / 2
        p.setFont(font)
        if shadow:
            p.setPen(QColor(0, 0, 0, int(_clamp(95 * alpha * self._scene.text_shadow, 0, 255))))
            p.drawText(QPointF(x, base_y + 0.0026 * self.height()), s)
        p.setPen(_col(rgb, 255 * _clamp(alpha)))
        p.drawText(QPointF(x, base_y), s)

    def _ring(self, p, c, r, frac, thick, c1, c2, alpha, glow=True, spin=0.0, loop=False):
        rect = QRectF(c.x() - r, c.y() - r, 2 * r, 2 * r)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(255, 255, 255, int(24 * alpha)), thick))
        p.drawEllipse(rect)
        if frac <= 0.0005:
            return
        g = QConicalGradient(c, 90 + spin)
        if loop:
            g.setColorAt(0.0, _col(c1, 255 * alpha))
            g.setColorAt(0.5, _col(c2, 255 * alpha))
            g.setColorAt(1.0, _col(c1, 255 * alpha))
        else:
            g.setColorAt(0.0, _col(c2, 255 * alpha))
            g.setColorAt(1.0, _col(c1, 255 * alpha))
        span = int(-frac * 360 * 16)
        if glow:
            gg = QConicalGradient(c, 90 + spin)
            if loop:
                gg.setColorAt(0.0, _col(c1, 55 * alpha))
                gg.setColorAt(0.5, _col(c2, 55 * alpha))
                gg.setColorAt(1.0, _col(c1, 55 * alpha))
            else:
                gg.setColorAt(0.0, _col(c2, 55 * alpha))
                gg.setColorAt(1.0, _col(c1, 55 * alpha))
            pen = QPen(QBrush(gg), thick * 3.2)
            pen.setCapStyle(Qt.RoundCap)
            p.setPen(pen)
            p.drawArc(rect, 90 * 16, span)
        pen = QPen(QBrush(g), thick)
        pen.setCapStyle(Qt.RoundCap)
        p.setPen(pen)
        p.drawArc(rect, 90 * 16, span)
        if frac < 0.999:
            ang = math.radians(90 - frac * 360)
            hx, hy = c.x() + r * math.cos(ang), c.y() - r * math.sin(ang)
            p.setPen(Qt.NoPen)
            p.setBrush(_col((255, 255, 255), 240 * alpha))
            p.drawEllipse(QPointF(hx, hy), thick * 0.55, thick * 0.55)

    def _clock_str(self):
        r = max(0, self._remaining)
        hh, rem = divmod(r, 3600)
        mm, ss = divmod(rem, 60)
        return f"{hh}:{mm:02d}:{ss:02d}" if hh else f"{mm:02d}:{ss:02d}"

    def _paint_clock(self, p, c, alpha, pulse):
        s = self._clock_str()
        dw = self._dig_w
        ls = 0.012 * self.height()
        cw = dw * 0.36
        total = sum(cw if ch == ":" else dw for ch in s) + ls * (len(s) - 1)
        fm = QFontMetricsF(self._f_clock)
        cap = self._cap_h
        base = c.y() + cap / 2
        x = c.x() - total / 2
        a1, a2 = self._scene.accent
        glow_rgb = _mix(a1, a2, 0.5)
        p.save()
        fit = min(1.0, (2 * 0.30 * self.height() * 0.84) / max(total, 1.0))
        pulse = pulse * fit
        if pulse != 1.0:
            p.translate(c)
            p.scale(pulse, pulse)
            p.translate(-c.x(), -c.y())
        p.setFont(self._f_clock)
        colon_a = 0.55 + 0.45 * (0.5 + 0.5 * math.sin(self._rt * math.pi))
        off = 0.0035 * self.height()
        for ch in s:
            if ch == ":":
                rad = cap * 0.038
                cx = x + cw / 2
                p.setPen(Qt.NoPen)
                p.setBrush(_col((245, 247, 255), 255 * alpha * colon_a))
                p.drawEllipse(QPointF(cx, c.y() - cap * 0.17), rad, rad)
                p.drawEllipse(QPointF(cx, c.y() + cap * 0.17), rad, rad)
                x += cw + ls
                continue
            gx = x + (dw - fm.horizontalAdvance(ch)) / 2
            for ox, oy in ((-off, 0), (off, 0), (0, -off), (0, off)):
                p.setPen(_col(glow_rgb, 26 * alpha))
                p.drawText(QPointF(gx + ox, base + oy), ch)
            p.setPen(QColor(0, 0, 0, int(80 * alpha)))
            p.drawText(QPointF(gx, base + off * 1.4), ch)
            p.setPen(_col((247, 248, 255), 255 * alpha))
            p.drawText(QPointF(gx, base), ch)
            x += dw + ls
        p.restore()

    def _quote_alpha(self):
        k = _smooth((self._rt - self._q_t0) / 1.4)
        return k

    def _paint_hud(self, p, w, h, c):
        u = h / 1080.0
        sc = self._scene
        a1, a2 = sc.accent
        pk = self._pause_k
        base_a = sc.hud_dim * (1.0 - 0.62 * pk)
        r = 0.30 * h
        thick = max(3.0, 0.0042 * h)

        # halo lembut di belakang jam
        halo = QRadialGradient(c, r * 1.35)
        halo.setColorAt(0, _col(_mix(a1, a2, 0.4), 34 * base_a))
        halo.setColorAt(1, _col(a1, 0))
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(halo))
        p.drawEllipse(c, r * 1.35, r * 1.35)

        # progress (interpolasi halus di antara update_time per detik)
        sub = 0.0 if self._paused else _clamp(self._rt - self._upd_rt, 0.0, 1.0)
        elapsed = _clamp(self._total - self._remaining + (sub if self._remaining > 0 else 0), 0, self._total)
        frac = elapsed / self._total
        self._ring(p, c, r, frac, thick, a1, a2, base_a)

        # kicker + tugas
        left = self._remaining
        kicker = "HAMPIR SELESAI!" if 0 < left <= 60 else "LAGI FOKUS"
        self._text(p, kicker, self._f_kicker, (190, 200, 235), 0.7 * base_a, c.x(), c.y() - 0.168 * h)
        if self._task:
            self._text(p, self._task, self._f_task, (236, 239, 255), 0.92 * base_a, c.x(),
                       c.y() - 0.118 * h, max_w=2 * r * 0.82)

        # jam
        pulse = 1.0
        if 0 < left <= 10 and not self._paused:
            pulse = 1.0 + 0.022 * (0.5 + 0.5 * math.sin(self._rt * 2 * math.pi))
        self._paint_clock(p, c, base_a * (1.0 - pk), pulse)

        # label adegan (mis. instruksi napas)
        lab = sc.label(self._st)
        if lab:
            self._text(p, lab, self._f_label, (210, 225, 255), 0.8 * base_a, c.x(), c.y() + 0.145 * h)

        # kutipan
        if self._show_quotes:
            qy = c.y() + r + 0.072 * h
            ka = self._quote_alpha()
            if self._q_prev is not None and ka < 1.0:
                self._text(p, QUOTES[self._q_prev], self._f_quote, (210, 216, 240),
                           0.7 * base_a * (1 - ka), c.x(), qy, max_w=w * 0.8)
            self._text(p, QUOTES[self._q_i], self._f_quote, (210, 216, 240), 0.72 * base_a * ka,
                       c.x(), qy, max_w=w * 0.8)

        # jeda
        if pk > 0.02:
            self._text(p, "Dijeda", self._f_big, (255, 255, 255), pk, c.x(), c.y() + 0.03 * h)
            self._text(p, "Spasi untuk lanjut", self._f_small, (205, 212, 240), 0.85 * pk, c.x(),
                       c.y() + 0.09 * h)

    def _paint_celebration(self, p, w, h, c):
        ct = self._rt - self._cele_t0
        green, gold = (52, 211, 153), (250, 204, 21)
        r = 0.30 * h
        thick = max(3.0, 0.0042 * h)
        fade = _smooth(ct / 0.5)
        halo = QRadialGradient(c, r * 1.5)
        halo.setColorAt(0, QColor(250, 204, 21, int(46 * fade)))
        halo.setColorAt(1, QColor(250, 204, 21, 0))
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(halo))
        p.drawEllipse(c, r * 1.5, r * 1.5)
        self._ring(p, c, r, 1.0, thick, green, gold, fade, spin=ct * 60, loop=True)

        k = _out_back(ct / 0.7)
        p.save()
        p.translate(c.x(), c.y() - 0.02 * h)
        p.scale(max(k, 0.01), max(k, 0.01))
        self._text(p, "Sesi selesai!", self._f_big, (255, 255, 255), fade, 0, 0)
        p.restore()
        cnt = int(self._cele_points * _smooth((ct - 0.35) / 1.2))
        pa = _smooth((ct - 0.3) / 0.5)
        p.save()
        p.translate(c.x(), c.y() + 0.085 * h)
        s2 = 0.9 + 0.1 * _out_back((ct - 0.3) / 0.6)
        p.scale(s2, s2)
        self._text(p, f"+{cnt} poin", self._f_med, gold, pa, 0, 0)
        p.restore()
        self._text(p, "Kerja bagus. Tarik napas, kamu hebat.", self._f_quote, (210, 216, 240),
                   0.75 * _smooth((ct - 1.0) / 0.6), c.x(), c.y() + r + 0.072 * h)
        self._text(p, "klik atau tekan tombol apa saja", self._f_small, (200, 205, 230),
                   0.5 * _smooth((ct - 1.8) / 0.6), c.x(), h * 0.94)

    def _paint_flash(self, p, w, h):
        if self._flash_t0 is None:
            return
        ft = self._rt - self._flash_t0
        dur = 3.2
        env = _clamp(1 - ft / dur) ** 1.4
        pulse = 0.5 + 0.5 * math.sin(ft * 2 * math.pi / 0.9 - math.pi / 2)
        a = env * (0.55 + 0.45 * pulse)
        g = QRadialGradient(w / 2, h / 2, math.hypot(w, h) / 2)
        g.setColorAt(0.0, QColor(255, 40, 60, 0))
        g.setColorAt(0.45, QColor(255, 40, 60, int(22 * a)))
        g.setColorAt(1.0, QColor(255, 30, 55, int(185 * a)))
        p.fillRect(0, 0, w, h, QBrush(g))
        pa = _smooth(ft / 0.25) * _clamp((dur - ft) / 0.6)
        if pa > 0.01:
            f = QFont(self._family)
            f.setPixelSize(max(12, int(0.026 * h)))
            f.setWeight(QFont.DemiBold)
            fm = QFontMetricsF(f)
            tw = fm.horizontalAdvance(self._flash_text)
            ph, pw = 0.062 * h, tw + 0.07 * h
            rect = QRectF((w - pw) / 2, 0.1 * h - (1 - _smooth(ft / 0.3)) * 0.02 * h, pw, ph)
            p.setPen(QPen(QColor(255, 120, 130, int(150 * pa)), 1.2))
            p.setBrush(QColor(60, 8, 16, int(215 * pa)))
            p.drawRoundedRect(rect, ph / 2, ph / 2)
            p.setFont(f)
            p.setPen(QColor(255, 205, 210, int(255 * pa)))
            p.drawText(rect, Qt.AlignCenter, self._flash_text)



