# hardlock.py - helpers for entering/exiting fullscreen hard-lock behavior
from PyQt5 import QtCore, QtWidgets
import traceback, sys, os

class FocusOverlay(QtWidgets.QWidget):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowFlags(
            QtCore.Qt.FramelessWindowHint |
            QtCore.Qt.WindowStaysOnTopHint |
            QtCore.Qt.Dialog
        )
        self.setAttribute(QtCore.Qt.WA_TransparentForMouseEvents, False)
        self.setStyleSheet("background: rgba(0,0,0,160);")
        self.hide()

    def show_overlay(self):
        try:
            w = self.parent()
            # FIX: pastikan overlay selalu ikut ukuran window fullscreen
            self.setGeometry(0, 0, w.width(), w.height())
            self.setFixedSize(w.width(), w.height())
            self.show()
        except Exception:
            # jangan biarkan overlay crash app
            try:
                with open("hardlock_error.log", "a", encoding="utf-8") as fh:
                    fh.write("Overlay show error:\\n")
                    fh.write(traceback.format_exc())
            except Exception:
                pass

    def hide_overlay(self):
        try:
            self.hide()
        except Exception:
            pass

def enter_hard_lock(window):
    """
    Enter fullscreen hard-lock in a safe way:
    1) showFullScreen immediate
    2) schedule raise/activate delayed
    3) schedule overlay show delayed
    Surround with try/except to avoid unhandled exceptions causing force-stop.
    """
    try:
        window.hard_lock_active = True
        # immediate request to full screen, but don't force raise/activate synchronously
        window.showFullScreen()
        window.setWindowFlag(QtCore.Qt.WindowStaysOnTopHint, True)
        window.show()

        # let OS/Qt settle, then raise & activate
        QtCore.QTimer.singleShot(200, lambda: safe_call(window.raise_))
        QtCore.QTimer.singleShot(300, lambda: safe_call(window.activateWindow))

        # show overlay a bit later so it's correctly sized
        QtCore.QTimer.singleShot(350, lambda: safe_call(window.overlay.show_overlay))
    except Exception:
        # log but do not crash
        try:
            with open("hardlock_error.log", "a", encoding="utf-8") as fh:
                fh.write("enter_hard_lock error:\\n")
                fh.write(traceback.format_exc())
        except Exception:
            pass

def exit_hard_lock(window):
    """
    Exit hard lock in a safe/delayed manner to avoid race conditions.
    """
    try:
        window.hard_lock_active = False
        # hide overlay immediately (nonblocking)
        QtCore.QTimer.singleShot(0, lambda: safe_call(window.overlay.hide_overlay))

        # remove always-on-top and return to normal with slight delays
        QtCore.QTimer.singleShot(50, lambda: safe_call(lambda: window.setWindowFlag(QtCore.Qt.WindowStaysOnTopHint, False)))
        QtCore.QTimer.singleShot(120, lambda: safe_call(window.showNormal))
        QtCore.QTimer.singleShot(200, lambda: safe_call(window.raise_))
        QtCore.QTimer.singleShot(260, lambda: safe_call(window.activateWindow))
    except Exception:
        try:
            with open("hardlock_error.log", "a", encoding="utf-8") as fh:
                fh.write("exit_hard_lock error:\\n")
                fh.write(traceback.format_exc())
        except Exception:
            pass

def safe_call(fn):
    """Call function safely and log exceptions."""
    try:
        fn()
    except Exception:
        try:
            with open("hardlock_error.log", "a", encoding="utf-8") as fh:
                import traceback
                fh.write("safe_call exception:\\n")
                fh.write(traceback.format_exc())
        except Exception:
            pass
