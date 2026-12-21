"""Liquid glass (gaya Apple) untuk PyQt5, hitungan numpy yang dihitung-di-muka.

Ide dasar bevel + refraksi terinspirasi dari github.com/neomosh8/pyglass (MIT);
implementasi ini ditulis ulang dari nol dan memakai backdrop dari QImage, bukan screen grab.

Alur: semua yang statis (jarak ke tepi, normal, indeks sampling per kanal warna, lapisan cahaya)
dihitung SEKALI per ukuran. Per frame cuma: crop backdrop -> frost (scale turun/naik Qt) ->
3x gather -> multiply-add -> QImage premultiplied. Kalau numpy tidak ada, jatuh ke pill
frosted biasa (tanpa refraksi) lewat QPainter.
"""
import math

from PyQt5.QtCore import Qt, QRect, QRectF, QPointF
from PyQt5.QtGui import (QImage, QPainter, QColor, QPainterPath, QLinearGradient, QPen, QBrush)

try:
    import numpy as np
except Exception:  # pragma: no cover - dipakai saat numpy tidak terpasang
    np = None


def have_numpy():
    return np is not None


def _smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


class LiquidGlass:
    """Slab kaca rounded-rect. Semua ukuran masukan dalam piksel logis; dpr mengalikannya."""

    def __init__(self, w, h, radius, bevel, dpr=1.0, tint=0.30, strength=1.0,
                 lift=0.05, shadow=True, n_rim=2.0, chroma=0.025, frost=3):
        self.dpr = float(dpr)
        self.W = max(8, int(round(w * dpr)))
        self.H = max(8, int(round(h * dpr)))
        self.r = min(radius * dpr, min(self.W, self.H) / 2.0)
        self.bevel = max(2.0, min(bevel * dpr, min(self.W, self.H) / 2.0))
        self.pad = max(2, int(math.ceil(self.bevel * 0.85)))
        self.tint, self.strength, self.lift = tint, strength, lift
        self.n_rim, self.chroma = n_rim, chroma
        self.frost = max(2, int(round(frost * dpr)))
        self.want_shadow = shadow
        self.fast = np is not None
        self.shadow_img = None
        self.shadow_margin = 0
        if self.fast:
            try:
                self._build()
            except Exception:
                self.fast = False
        if shadow:
            try:
                self._build_shadow()
            except Exception:
                self.shadow_img = None

    # ------------------------------------------------------------------ precompute
    def _build(self):
        f32 = np.float32
        W, H, r, bev, pad, dpr = self.W, self.H, self.r, self.bevel, self.pad, self.dpr
        Wc, Hc = W + 2 * pad, H + 2 * pad
        ys, xs = np.mgrid[0:H, 0:W]
        ys = ys.astype(f32)
        xs = xs.astype(f32)
        px, py = xs + 0.5 - W / 2.0, ys + 0.5 - H / 2.0

        # jarak bertanda ke rounded rect (positif di dalam)
        qx, qy = np.abs(px) - (W / 2.0 - r), np.abs(py) - (H / 2.0 - r)
        ox, oy = np.maximum(qx, 0), np.maximum(qy, 0)
        ln = np.hypot(ox, oy)
        d = -(ln + np.minimum(np.maximum(qx, qy), 0) - r)
        cov = np.clip(d + 0.5, 0.0, 1.0)

        # arah keluar (di bidang layar)
        sx, sy = np.sign(px), np.sign(py)
        corner = ln > 1e-6
        iln = 1.0 / np.maximum(ln, 1e-6)
        horiz = qx > qy
        nx = np.where(corner, sx * ox * iln, np.where(horiz, sx, 0.0)).astype(f32)
        ny = np.where(corner, sy * oy * iln, np.where(horiz, 0.0, sy)).astype(f32)

        # bevel seperempat lingkaran: sin(theta) = xx, tan(theta) = xx / sqrt(1 - xx^2)
        xx = np.clip(1.0 - d / bev, 0.0, 0.985).astype(f32)
        sin_t = xx
        cos_t = np.sqrt(1.0 - xx * xx)
        nbase = 1.5 + (self.n_rim - 1.5) * xx * xx

        T = bev * 0.95 * self.strength
        maxd = 0.92 * pad
        idx = []
        for s in (1.0, 0.0, -1.0):          # urutan memori BGRA: B, G, R
            n = nbase * (1.0 + self.chroma * s)
            eta = 1.0 / n
            k = 1.0 - (eta * xx) ** 2
            coef = eta * cos_t - np.sqrt(k)            # < 0: sinar membelok ke dalam
            tz = -eta + coef * cos_t
            lat = coef / (-tz) * sin_t * T
            dx, dy = lat * nx, lat * ny
            mag = np.hypot(dx, dy)
            sc = np.minimum(1.0, maxd / np.maximum(mag, 1e-6))
            ix = np.clip(np.rint(xs + dx * sc), -pad, W + pad - 1).astype(np.intp) + pad
            iy = np.clip(np.rint(ys + dy * sc), -pad, H + pad - 1).astype(np.intp) + pad
            idx.append((iy * Wc + ix).ravel())
        self._idx = idx

        # ---- lapisan cahaya statis
        F = 0.035 + 0.965 * (1.0 - cos_t) ** 5                  # Schlick
        s2 = 2.0 * sin_t * cos_t
        rx, ry = s2 * nx, s2 * ny
        key = np.clip(-ry, 0, 1) ** 1.4                         # lampu utama dari atas
        fill = np.clip(ry, 0, 1) ** 2                           # fill dingin dari bawah
        side = np.clip(np.abs(rx), 0, 1) ** 2 * 0.35
        gain = 3.4
        refl = [F * gain * (key * kc + fill * 0.55 * fc + side * 0.8 * sc2)
                for kc, fc, sc2 in ((1.00, 0.60, 0.9), (0.97, 0.75, 0.95), (0.92, 1.00, 1.0))]  # R,G,B

        # garis rim tipis + sedikit spektrum, terang di sudut berseberangan
        l1 = np.clip(nx * -0.55 + ny * -0.83, 0, 1) ** 1.6
        l2 = np.clip(nx * 0.55 + ny * 0.83, 0, 1) ** 2.0 * 0.75
        amp = 0.16 + 0.84 * np.clip(l1 + l2, 0, 1)
        wpx = 0.85 * dpr
        line = np.exp(-(((d - 0.9 * dpr) / wpx) ** 2)) * amp
        ang = np.arctan2(ny, nx) / (2 * math.pi)
        spec = [0.82 + 0.18 * np.cos(2 * math.pi * (ang + o)) for o in (0.0, 1 / 3.0, 2 / 3.0)]  # R,G,B
        glow = (xx ** 3) * 0.085 * (0.35 + 0.65 * np.clip(l1 + l2, 0, 1))

        hn = ys / H
        sheen = np.clip(1.0 - hn / 0.5, 0, 1) ** 1.7 * 0.12 * np.clip(d / (1.5 * dpr), 0, 1)
        belly = np.clip((hn - 0.62) / 0.38, 0, 1) ** 2 * 0.04

        tint = self.tint * (1.0 - 0.45 * xx)
        kmul = (1.0 - tint) * (1.0 - 0.8 * F)
        R_add = refl[0] + line * spec[0] + glow + sheen + self.lift + belly * 0.5
        G_add = refl[1] + line * spec[1] + glow + sheen + self.lift + belly * 0.8
        B_add = refl[2] + line * spec[2] + glow + sheen + self.lift + belly * 1.0
        adds = [B_add, G_add, R_add]                           # urutan memori
        self._K = [(kmul * cov).astype(f32).ravel() for _ in range(3)]
        self._ADD = [(255.0 * a * cov + 0.5).astype(f32).ravel() for a in adds]
        self._A = (255.0 * cov).astype(f32).ravel()
        N = W * H
        self._out = np.empty((N, 4), np.uint8)
        self._out[:, 3] = self._A.astype(np.uint8)
        self._g32 = np.empty(N, np.uint32)
        self._tmp = np.empty(N, f32)

    def _build_shadow(self):
        m = int(round(34 * self.dpr))
        self.shadow_margin = m
        blur = 16 * self.dpr
        off = 9 * self.dpr
        W2, H2 = self.W + 2 * m, self.H + 2 * m
        if np is None:
            img = QImage(W2, H2, QImage.Format_ARGB32_Premultiplied)
            img.fill(Qt.transparent)
            p = QPainter(img)
            p.setRenderHint(QPainter.Antialiasing)
            p.setPen(Qt.NoPen)
            for i in range(10):
                g = i * blur / 9.0
                p.setBrush(QColor(0, 0, 0, 9))
                rr = QRectF(m - g, m + off - g, self.W + 2 * g, self.H + 2 * g)
                p.drawRoundedRect(rr, self.r + g, self.r + g)
            p.end()
        else:
            ys, xs = np.mgrid[0:H2, 0:W2]
            px = xs + 0.5 - W2 / 2.0
            py = ys + 0.5 - (H2 / 2.0 + off - 0)
            qx, qy = np.abs(px) - (self.W / 2.0 - self.r), np.abs(py) - (self.H / 2.0 - self.r)
            sd = np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - self.r
            a = 0.50 * (1.0 - _smoothstep(-blur * 0.6, blur, sd)) ** 1.5
            buf = np.zeros((H2, W2, 4), np.uint8)
            buf[..., 2] = 0
            buf[..., 3] = np.clip(a * 255, 0, 255).astype(np.uint8)
            img = QImage(buf.data, W2, H2, W2 * 4, QImage.Format_ARGB32_Premultiplied).copy()
        img.setDevicePixelRatio(self.dpr)
        self.shadow_img = img

    # ------------------------------------------------------------------ per frame
    def render(self, src, lx, ly, src_dpr=None):
        """src: QImage backdrop pada src_dpr; (lx, ly) pojok slab dalam piksel logis.
        Kalau src_dpr > dpr kaca (layar HiDPI), crop diperkecil sekalian saat frost."""
        pad = self.pad
        Wc, Hc = self.W + 2 * pad, self.H + 2 * pad
        ratio = (src_dpr or self.dpr) / self.dpr
        crop = src.copy(QRect(int(round(lx * (src_dpr or self.dpr) - pad * ratio)),
                              int(round(ly * (src_dpr or self.dpr) - pad * ratio)),
                              int(round(Wc * ratio)), int(round(Hc * ratio))))
        fz = self.frost
        small = crop.scaled(max(1, Wc // fz), max(1, Hc // fz), Qt.IgnoreAspectRatio,
                            Qt.SmoothTransformation)
        crop = small.scaled(Wc, Hc, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        if crop.format() != QImage.Format_RGB32:
            crop = crop.convertToFormat(QImage.Format_RGB32)
        if self.fast:
            try:
                img = self._render_fast(crop, Wc, Hc)
                img.setDevicePixelRatio(self.dpr)
                return img
            except Exception:
                self.fast = False
        img = self._render_fallback(crop, Wc, Hc)
        img.setDevicePixelRatio(self.dpr)
        return img

    def _render_fast(self, crop, Wc, Hc):
        ptr = crop.constBits()
        ptr.setsize(crop.sizeInBytes())
        src32 = np.frombuffer(ptr, np.uint32)
        if src32.size != Wc * Hc:               # bytesPerLine padding (jarang)
            src32 = np.ascontiguousarray(
                np.frombuffer(ptr, np.uint8).reshape(Hc, crop.bytesPerLine())[:, :Wc * 4]).view(np.uint32).ravel()
        g32, tmp, out = self._g32, self._tmp, self._out
        g8 = g32.view(np.uint8)
        for c in range(3):
            np.take(src32, self._idx[c], out=g32, mode="clip")
            np.multiply(g8[c::4], self._K[c], out=tmp)
            np.add(tmp, self._ADD[c], out=tmp)
            np.minimum(tmp, self._A, out=tmp)
            out[:, c] = tmp
        img = QImage(out.data, self.W, self.H, self.W * 4, QImage.Format_ARGB32_Premultiplied)
        img._buf = out      # jaga buffer tetap hidup selama QImage dipakai
        return img

    def _render_fallback(self, crop, Wc, Hc):
        """Tanpa numpy: pill frosted biasa (tanpa refraksi)."""
        pad, W, H = self.pad, self.W, self.H
        img = QImage(W, H, QImage.Format_ARGB32_Premultiplied)
        img.fill(Qt.transparent)
        p = QPainter(img)
        p.setRenderHint(QPainter.Antialiasing)
        path = QPainterPath()
        path.addRoundedRect(QRectF(0, 0, W, H), self.r, self.r)
        p.setClipPath(path)
        p.drawImage(0, 0, crop, pad, pad, W, H)
        p.fillRect(0, 0, W, H, QColor(10, 12, 24, int(255 * (self.tint + 0.12))))
        g = QLinearGradient(0, 0, 0, H)
        g.setColorAt(0.0, QColor(255, 255, 255, 52))
        g.setColorAt(0.5, QColor(255, 255, 255, 8))
        g.setColorAt(1.0, QColor(255, 255, 255, 0))
        p.fillRect(0, 0, W, H, QBrush(g))
        p.setClipping(False)
        rg = QLinearGradient(0, 0, W, H)
        rg.setColorAt(0.0, QColor(255, 255, 255, 190))
        rg.setColorAt(0.35, QColor(255, 255, 255, 50))
        rg.setColorAt(0.65, QColor(255, 255, 255, 50))
        rg.setColorAt(1.0, QColor(255, 255, 255, 150))
        p.setPen(QPen(QBrush(rg), max(1.0, self.dpr)))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(QRectF(0.5, 0.5, W - 1, H - 1), self.r, self.r)
        p.end()
        return img
