"""Bikin assets/icon.png (256) dan assets/icon.ico (16..256).

Gambarnya sama dengan main.make_icon(): kotak membulat gradien + cincin.
Jalankan dari mana saja: python tools/make_icon.py
"""
import os
import struct
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5 import QtCore, QtGui

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "assets")
SIZES = (16, 24, 32, 48, 64, 128, 256)


def render(size):
    img = QtGui.QImage(size, size, QtGui.QImage.Format_ARGB32)
    img.fill(QtCore.Qt.transparent)
    p = QtGui.QPainter(img)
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
    return img


def png_bytes(img):
    ba = QtCore.QByteArray()
    buf = QtCore.QBuffer(ba)
    buf.open(QtCore.QIODevice.WriteOnly)
    img.save(buf, "PNG")
    buf.close()
    return bytes(ba)


def write_ico(path, entries):
    """ICO manual dengan isi PNG (didukung Windows Vista ke atas)."""
    head = struct.pack("<HHH", 0, 1, len(entries))
    offset = 6 + 16 * len(entries)
    dirs, blobs = b"", b""
    for size, data in entries:
        w = 0 if size >= 256 else size
        dirs += struct.pack("<BBBBHHII", w, w, 0, 0, 1, 32, len(data), offset)
        blobs += data
        offset += len(data)
    with open(path, "wb") as f:
        f.write(head + dirs + blobs)


def main():
    app = QtGui.QGuiApplication.instance() or QtGui.QGuiApplication(sys.argv[:1])
    os.makedirs(OUT, exist_ok=True)
    pngs = [(s, png_bytes(render(s))) for s in SIZES]
    with open(os.path.join(OUT, "icon.png"), "wb") as f:
        f.write(dict(pngs)[256])
    write_ico(os.path.join(OUT, "icon.ico"), pngs)
    print("OK ->", OUT)
    del app


if __name__ == "__main__":
    main()
