# ui_timer.py - jendela utama Fokus v2
import time
from datetime import datetime

from PyQt5 import QtCore, QtGui, QtWidgets

import theme
import data_manager as dm
from data_manager import save_data, append_history, record_session, get_stats
from widgets import (ProgressRing, Toast, StatTile, PointsBadge, WeekBars,
                     ConfirmOverlay, fade_in)

try:
    from focus_screen import FocusScreen, SCENES
except Exception:  # pragma: no cover - jaga-jaga kalau modul gagal import
    FocusScreen = None
    SCENES = [("aurora", "Aurora")]

DURATION_PRESETS = [10, 15, 25, 45, 60, 90]
MIN_MIN, MAX_MIN, STEP_MIN = 5, 180, 5


def _greeting():
    h = datetime.now().hour
    if h < 11:
        return "Selamat pagi"
    if h < 15:
        return "Selamat siang"
    if h < 18:
        return "Selamat sore"
    return "Selamat malam"


def _card(margins=(20, 18, 20, 18), spacing=10):
    f = QtWidgets.QFrame()
    f.setObjectName("Card")
    lay = QtWidgets.QVBoxLayout(f)
    lay.setContentsMargins(*margins)
    lay.setSpacing(spacing)
    return f, lay


def _label(text, name=None):
    l = QtWidgets.QLabel(text)
    if name:
        l.setObjectName(name)
    return l


class TaskRow(QtWidgets.QWidget):
    """Satu baris tugas: checkbox + teks. Teks transparan buat mouse supaya
    klik tetap memilih item di list."""
    toggled = QtCore.pyqtSignal(bool)

    def __init__(self, text, done, parent=None):
        super().__init__(parent)
        lay = QtWidgets.QHBoxLayout(self)
        lay.setContentsMargins(6, 2, 6, 2)
        lay.setSpacing(10)
        self.check = QtWidgets.QCheckBox()
        self.check.setChecked(done)
        self.check.toggled.connect(self.toggled)
        self.label = QtWidgets.QLabel(text)
        self.label.setToolTip(text)
        self.label.setWordWrap(True)
        self.label.setAttribute(QtCore.Qt.WA_TransparentForMouseEvents)
        p = theme.current()
        if done:
            self.label.setStyleSheet(
                f"color: {p['text_faint']}; text-decoration: line-through;")
        lay.addWidget(self.check)
        lay.addWidget(self.label, 1)


class ElidedLabel(QtWidgets.QLabel):
    """Label satu baris; teks panjang dipotong dengan ellipsis, teks penuh di tooltip."""

    def __init__(self, text="", parent=None):
        super().__init__(parent)
        self._full = ""
        self.setMinimumWidth(40)
        self.set_full_text(text)

    def set_full_text(self, text):
        self._full = text
        self.setToolTip(text)
        self._elide()

    def _elide(self):
        fm = QtGui.QFontMetrics(self.font())
        w = max(10, self.width() - 4)
        self.setText(fm.elidedText(self._full, QtCore.Qt.ElideRight, w))

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._elide()


class MainWindow(QtWidgets.QMainWindow):
    def __init__(self, data):
        super().__init__()
        self.data = dm.normalize(data) if hasattr(dm, "normalize") else data
        self.setWindowTitle("Fokus")
        self.setMinimumSize(1000, 620)
        avail = QtWidgets.QApplication.primaryScreen().availableGeometry()
        self.resize(min(1280, avail.width()), min(800, max(620, avail.height() - 40)))

        self.screen_widget = None          # FocusScreen aktif
        self.focus_timer = QtCore.QTimer(self)
        self.focus_timer.timeout.connect(self._tick)
        self.remaining_seconds = 0
        self._locked_minutes = None
        self._session_task = None          # dict tugas yang lagi difokuskan
        self._session_text = ""
        self._finishing = False
        self._last_penalty = 0.0
        self._selected_task = None         # dict tugas terpilih
        self._minutes = self._initial_minutes()

        self.build_ui()
        self.refresh_ui(animate=False)
        QtCore.QTimer.singleShot(0, lambda: fade_in(self.centralWidget(), 350))

    # ------------------------------------------------------------ helpers
    @property
    def session_active(self):
        return self.screen_widget is not None

    def _settings(self):
        return self.data.setdefault("settings", {})

    def _initial_minutes(self):
        try:
            m = int(self.data.get("settings", {}).get("focus_min", 25))
        except Exception:
            m = 25
        return max(MIN_MIN, min(MAX_MIN, m))

    def _penalty(self):
        try:
            return max(0, int(self.data.get("penalty_points", 5)))
        except Exception:
            return 5

    def _tasks(self):
        return self.data.setdefault("tasks", [])

    # ---------------------------------------------------------------- UI
    def build_ui(self):
        root = QtWidgets.QWidget()
        outer = QtWidgets.QVBoxLayout(root)
        outer.setContentsMargins(28, 22, 28, 24)
        outer.setSpacing(18)

        outer.addLayout(self._build_header())

        body = QtWidgets.QHBoxLayout()
        body.setSpacing(18)
        body.addWidget(self._build_tasks_card(), 5)
        body.addWidget(self._build_timer_card(), 7)
        body.addWidget(self._build_rewards_card(), 5)
        outer.addLayout(body, 1)
        self.setCentralWidget(root)

    def _build_header(self):
        h = QtWidgets.QHBoxLayout()
        h.setSpacing(14)
        brand = QtWidgets.QVBoxLayout()
        brand.setSpacing(0)
        self.brand_label = _label("fokus.", "H1")
        self.greet_label = _label("", "Muted")
        brand.addWidget(self.brand_label)
        brand.addWidget(self.greet_label)
        h.addLayout(brand)
        h.addStretch(1)

        self.points_badge = PointsBadge()
        h.addWidget(self.points_badge)

        self.streak_label = _label("", "Muted")
        h.addWidget(self.streak_label)

        self.theme_btn = QtWidgets.QPushButton("☾")
        self.theme_btn.setObjectName("Icon")
        self.theme_btn.setToolTip("Ganti tema")
        self.theme_btn.setCursor(QtCore.Qt.PointingHandCursor)
        self.theme_btn.clicked.connect(self.toggle_theme)
        h.addWidget(self.theme_btn)

        self.admin_btn = QtWidgets.QPushButton("⚙")
        self.admin_btn.setObjectName("Icon")
        self.admin_btn.setToolTip("Admin (PIN)")
        self.admin_btn.setCursor(QtCore.Qt.PointingHandCursor)
        self.admin_btn.clicked.connect(self.open_admin)
        h.addWidget(self.admin_btn)
        return h

    def _build_tasks_card(self):
        card, lay = _card()
        top = QtWidgets.QHBoxLayout()
        top.addWidget(_label("Tugas", "H2"))
        top.addStretch(1)
        self.task_count = _label("", "Muted")
        top.addWidget(self.task_count)
        lay.addLayout(top)

        row = QtWidgets.QHBoxLayout()
        row.setSpacing(8)
        self.task_in = QtWidgets.QLineEdit()
        self.task_in.setPlaceholderText("Apa yang mau dikerjain?")
        self.task_in.returnPressed.connect(self.add_task)
        row.addWidget(self.task_in, 1)
        self.add_task_btn = QtWidgets.QPushButton("Tambah")
        self.add_task_btn.setCursor(QtCore.Qt.PointingHandCursor)
        self.add_task_btn.clicked.connect(self.add_task)
        row.addWidget(self.add_task_btn)
        lay.addLayout(row)

        self.task_list = QtWidgets.QListWidget()
        self.task_list.setObjectName("TaskList")
        self.task_list.setVerticalScrollMode(QtWidgets.QAbstractItemView.ScrollPerPixel)
        self.task_list.setSpacing(2)
        self.task_list.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
        self.task_list.customContextMenuRequested.connect(self._task_menu)
        self.task_list.itemDoubleClicked.connect(self._task_double)
        self.task_list.currentRowChanged.connect(self._on_task_selected)
        lay.addWidget(self.task_list, 1)

        self.task_empty = _label("Belum ada tugas.\nTulis satu di atas, kecil juga gapapa.", "Muted")
        self.task_empty.setAlignment(QtCore.Qt.AlignCenter)
        lay.addWidget(self.task_empty)
        return card

    def _build_timer_card(self):
        card, lay = _card((28, 20, 28, 20), 8)
        lay.setAlignment(QtCore.Qt.AlignTop)

        self.session_kicker = _label("SIAP FOKUS", "Kicker")
        self.session_kicker.setAlignment(QtCore.Qt.AlignCenter)
        lay.addWidget(self.session_kicker)
        self.selected_label = ElidedLabel("Pilih tugas dulu di sebelah kiri")
        self.selected_label.setObjectName("H2")
        self.selected_label.setAlignment(QtCore.Qt.AlignCenter)
        lay.addWidget(self.selected_label)

        self.ring = ProgressRing(thickness=14)
        self.ring.setMinimumSize(140, 140)
        self.ring.setMaximumSize(300, 300)
        lay.addWidget(self.ring, 1, QtCore.Qt.AlignHCenter)

        # chip durasi
        chips = QtWidgets.QHBoxLayout()
        chips.setSpacing(8)
        chips.addStretch(1)
        self.chip_group = QtWidgets.QButtonGroup(self)
        self.chip_group.setExclusive(False)
        self.chips = {}
        for m in DURATION_PRESETS:
            b = QtWidgets.QPushButton(str(m))
            b.setObjectName("Chip")
            b.setCheckable(True)
            b.setCursor(QtCore.Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, mm=m: self.set_minutes(mm))
            self.chips[m] = b
            chips.addWidget(b)
        chips.addStretch(1)
        lay.addLayout(chips)

        step = QtWidgets.QHBoxLayout()
        step.setSpacing(10)
        step.addStretch(1)
        self.minus_btn = QtWidgets.QPushButton("−")
        self.minus_btn.setObjectName("Icon")
        self.minus_btn.setToolTip("Kurangi 5 menit")
        self.minus_btn.clicked.connect(lambda: self.set_minutes(self._minutes - STEP_MIN))
        self.dur_label = _label("", "H2")
        self.dur_label.setAlignment(QtCore.Qt.AlignCenter)
        self.dur_label.setMinimumWidth(110)
        self.plus_btn = QtWidgets.QPushButton("+")
        self.plus_btn.setObjectName("Icon")
        self.plus_btn.setToolTip("Tambah 5 menit")
        self.plus_btn.clicked.connect(lambda: self.set_minutes(self._minutes + STEP_MIN))
        step.addWidget(self.minus_btn)
        step.addWidget(self.dur_label)
        step.addWidget(self.plus_btn)
        step.addSpacing(18)
        step.addWidget(_label("Suasana", "Muted"))
        self.scene_combo = QtWidgets.QComboBox()
        for sid, name in SCENES:
            self.scene_combo.addItem(name, sid)
        cur = self._settings().get("scene", "aurora")
        i = self.scene_combo.findData(cur)
        self.scene_combo.setCurrentIndex(max(0, i))
        self.scene_combo.currentIndexChanged.connect(self._scene_changed)
        step.addWidget(self.scene_combo)
        step.addStretch(1)
        lay.addLayout(step)

        self.start_btn = QtWidgets.QPushButton("Mulai Fokus")
        self.start_btn.setObjectName("Primary")
        self.start_btn.setCursor(QtCore.Qt.PointingHandCursor)
        self.start_btn.setMinimumHeight(52)
        self.start_btn.clicked.connect(self.start_focus)
        lay.addWidget(self.start_btn)
        self.hint_label = _label("", "Muted")
        self.hint_label.setAlignment(QtCore.Qt.AlignCenter)
        lay.addWidget(self.hint_label)

        tiles = QtWidgets.QHBoxLayout()
        tiles.setSpacing(12)
        self.tile_today = StatTile("Hari ini", "0", "menit fokus")
        self.tile_sessions = StatTile("Sesi", "0", "hari ini")
        self.tile_streak = StatTile("Streak", "0", "hari berturut")
        for t in (self.tile_today, self.tile_sessions, self.tile_streak):
            tiles.addWidget(t)
        lay.addLayout(tiles)
        self.week_bars = WeekBars()
        lay.addWidget(self.week_bars)
        return card

    def _build_rewards_card(self):
        card, lay = _card()
        lay.addWidget(_label("Hadiah", "H2"))
        self.reward_hint = _label("Kumpulin poin, tukar sama yang kamu suka.", "Muted")
        self.reward_hint.setWordWrap(True)
        lay.addWidget(self.reward_hint)

        self.reward_box = QtWidgets.QVBoxLayout()
        self.reward_box.setSpacing(8)
        lay.addLayout(self.reward_box)

        lay.addSpacing(6)
        lay.addWidget(_label("Aktivitas terbaru", "H2"))
        self.activity_box = QtWidgets.QVBoxLayout()
        self.activity_box.setSpacing(4)
        lay.addLayout(self.activity_box)
        lay.addStretch(1)
        return card

    # ------------------------------------------------------------ refresh
    def refresh_ui(self, animate=True):
        p = theme.current()
        self.greet_label.setText(f"{_greeting()}. Satu langkah kecil dulu.")
        self.points_badge.set_points(int(self.data.get("points", 0)), animate=animate)
        self.theme_btn.setText("☀" if self._is_dark() else "☾")
        self._apply_ring_colors()
        self._refresh_tasks()
        self._refresh_rewards()
        self._refresh_activity()
        self._refresh_stats()
        self._refresh_duration()
        self._update_start_state()

    def _is_dark(self):
        return bool(self._settings().get("dark_mode", True))

    def _apply_ring_colors(self):
        p = theme.current()
        self.ring.set_colors(p["border"], p["accent"], p["accent_2"], p["text"], p["text_dim"])
        self.ring.update()

    def _refresh_tasks(self):
        tasks = self._tasks()
        # pending dulu, selesai di bawah, urutan relatif dijaga
        order = [t for t in tasks if not t.get("done")] + [t for t in tasks if t.get("done")]
        self._task_order = order
        sel = self._selected_task
        self.task_list.blockSignals(True)
        self.task_list.clear()
        sel_row = -1
        for i, t in enumerate(order):
            it = QtWidgets.QListWidgetItem()
            row = TaskRow(str(t.get("text", "")), bool(t.get("done")))
            row.toggled.connect(lambda checked, task=t: self._set_done(task, checked))
            it.setSizeHint(QtCore.QSize(0, 44))
            self.task_list.addItem(it)
            self.task_list.setItemWidget(it, row)
            if t is sel:
                sel_row = i
        if sel_row >= 0:
            self.task_list.setCurrentRow(sel_row)
        else:
            self._selected_task = None
        self.task_list.blockSignals(False)
        done = sum(1 for t in tasks if t.get("done"))
        self.task_count.setText(f"{done}/{len(tasks)} selesai" if tasks else "")
        self.task_empty.setVisible(not tasks)
        self.task_list.setVisible(bool(tasks))
        self._refresh_selected_label()

    def _refresh_selected_label(self):
        t = self._selected_task
        if self.session_active:
            self.selected_label.set_full_text(self._session_text)
        elif t is not None and not t.get("done"):
            self.selected_label.set_full_text(str(t.get("text", "")))
        else:
            self.selected_label.set_full_text("Pilih tugas dulu di sebelah kiri")

    def _refresh_rewards(self):
        while self.reward_box.count():
            it = self.reward_box.takeAt(0)
            if it.widget():
                it.widget().hide()
                it.widget().deleteLater()
        pts = int(self.data.get("points", 0))
        rewards = self.data.get("rewards", [])
        for idx, r in enumerate(rewards):
            self.reward_box.addWidget(self._reward_row(idx, r, pts))
        self.reward_hint.setVisible(not rewards)
        if not rewards:
            self.reward_hint.setText("Belum ada hadiah. Tambah lewat menu admin.")

    def _reward_row(self, idx, r, pts):
        cost = max(1, int(r.get("cost", 1)))
        f = QtWidgets.QFrame()
        f.setObjectName("Card")
        lay = QtWidgets.QGridLayout(f)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setHorizontalSpacing(10)
        lay.setVerticalSpacing(8)
        name = _label(str(r.get("name", "Hadiah")))
        name.setStyleSheet("font-weight: 600;")
        name.setWordWrap(True)
        price = _label(f"{cost:,} poin".replace(",", "."), "Muted")
        bar = QtWidgets.QProgressBar()
        bar.setRange(0, 100)
        bar.setTextVisible(False)
        bar.setFixedHeight(6)
        bar.setValue(int(min(1.0, pts / cost) * 100))
        btn = QtWidgets.QPushButton("Tukar")
        btn.setCursor(QtCore.Qt.PointingHandCursor)
        can = pts >= cost
        btn.setObjectName("Primary" if can else "Ghost")
        btn.setStyleSheet("padding: 6px 16px; font-size: 13px; border-radius: 10px;")
        btn.setEnabled(not self.session_active)
        btn.clicked.connect(lambda _=False, i=idx: self.redeem(i))
        lay.addWidget(name, 0, 0)
        lay.addWidget(btn, 0, 1, 2, 1, QtCore.Qt.AlignVCenter)
        lay.addWidget(price, 1, 0)
        lay.addWidget(bar, 2, 0, 1, 2)
        lay.setColumnStretch(0, 1)
        return f

    def _refresh_activity(self):
        while self.activity_box.count():
            it = self.activity_box.takeAt(0)
            if it.widget():
                it.widget().hide()
                it.widget().deleteLater()
        hist = [str(h) for h in self.data.get("history", [])][-6:][::-1]
        if not hist:
            l = _label("Belum ada aktivitas.", "Muted")
            self.activity_box.addWidget(l)
        for h in hist:
            l = _label(h, "Muted")
            l.setWordWrap(True)
            self.activity_box.addWidget(l)

    def _refresh_stats(self):
        try:
            s = get_stats(self.data)
        except Exception:
            s = {"today_minutes": 0, "today_sessions": 0, "streak_days": 0, "week": [0] * 7}
        self.tile_today.set_value(str(s["today_minutes"]))
        self.tile_sessions.set_value(str(s["today_sessions"]))
        self.tile_streak.set_value(str(s["streak_days"]))
        self.week_bars.set_values(list(s.get("week", [0] * 7)))
        n = s["streak_days"]
        self.streak_label.setText(f"🔥 {n} hari" if n else "")

    def _refresh_duration(self):
        m = self._minutes
        self.dur_label.setText(f"{m} menit")
        for k, b in self.chips.items():
            b.blockSignals(True)
            b.setChecked(k == m)
            b.blockSignals(False)
        self.ring.set_center_text(f"{m:02d}:00", "menit fokus")
        self.ring.set_progress(0, animate=False)

    def _update_start_state(self):
        locked = self.session_active
        self.session_kicker.setText("SEDANG FOKUS" if locked else "SIAP FOKUS")
        for w in (self.minus_btn, self.plus_btn, self.scene_combo, self.start_btn,
                  self.task_in, self.add_task_btn, self.admin_btn, self.theme_btn):
            w.setEnabled(not locked)
        for b in self.chips.values():
            b.setEnabled(not locked)
        self.task_list.setEnabled(not locked)
        t = self._selected_task
        ok = t is not None and not t.get("done")
        if locked:
            self.hint_label.setText("Sesi lagi jalan di layar penuh.")
        elif not ok:
            self.hint_label.setText("Pilih tugas dulu, baru mulai.")
        else:
            pts = self._minutes * self._multiplier()
            self.hint_label.setText(f"Selesai = +{pts} poin")
        self.start_btn.setProperty("ready", ok)

    def _multiplier(self):
        try:
            return max(1, int(self.data.get("settings", {}).get("focus_multiplier", 2)))
        except Exception:
            return 2

    # ------------------------------------------------------------- tasks
    def add_task(self):
        if self.session_active:
            return
        text = self.task_in.text().strip()
        if not text:
            return
        task = {"text": text, "done": False}
        self._tasks().append(task)
        self._selected_task = task
        save_data(self.data)
        self.task_in.clear()
        self.refresh_ui(animate=False)

    def _on_task_selected(self, row):
        if 0 <= row < len(getattr(self, "_task_order", [])):
            self._selected_task = self._task_order[row]
        else:
            self._selected_task = None
        self._refresh_selected_label()
        self._update_start_state()

    def _set_done(self, task, done):
        if self.session_active and task is self._session_task:
            return
        task["done"] = bool(done)
        save_data(self.data)
        QtCore.QTimer.singleShot(0, lambda: self.refresh_ui(animate=False))

    def _task_double(self, item):
        if self.session_active:
            return
        self._on_task_selected(self.task_list.row(item))
        self.start_focus()

    def _task_menu(self, pos):
        if self.session_active:
            return
        item = self.task_list.itemAt(pos)
        if item is None:
            return
        row = self.task_list.row(item)
        task = self._task_order[row]
        self.task_list.setCurrentRow(row)
        m = QtWidgets.QMenu(self)
        a_start = m.addAction("Mulai fokus")
        a_start.setEnabled(not task.get("done"))
        a_done = m.addAction("Tandai belum selesai" if task.get("done") else "Tandai selesai")
        a_del = m.addAction("Hapus")
        act = m.exec_(self.task_list.viewport().mapToGlobal(pos))
        if act is a_start:
            self.start_focus()
        elif act is a_done:
            self._set_done(task, not task.get("done"))
        elif act is a_del:
            try:
                self._tasks().remove(task)
            except ValueError:
                pass
            if self._selected_task is task:
                self._selected_task = None
            save_data(self.data)
            self.refresh_ui(animate=False)

    # ---------------------------------------------------- duration/scene
    def set_minutes(self, m):
        if self.session_active:
            return
        self._minutes = max(MIN_MIN, min(MAX_MIN, int(m)))
        self._settings()["focus_min"] = self._minutes
        self._refresh_duration()
        self._update_start_state()

    def _scene_changed(self, _):
        sid = self.scene_combo.currentData()
        if sid:
            self._settings()["scene"] = sid
            save_data(self.data)

    # ----------------------------------------------------------- rewards
    def redeem(self, idx):
        if self.session_active:
            return
        rewards = self.data.get("rewards", [])
        if not (0 <= idx < len(rewards)):
            return
        r = rewards[idx]
        cost = int(r.get("cost", 1))
        name = str(r.get("name", "Hadiah"))
        if int(self.data.get("points", 0)) < cost:
            Toast.show_message(self, "Poinnya belum cukup, semangat dikit lagi.", "warning")
            return

        def do():
            if int(self.data.get("points", 0)) < cost:
                return
            self.data["points"] = max(0, int(self.data["points"]) - cost)
            append_history(self.data, f"Tukar hadiah {name} (-{cost} poin)")
            save_data(self.data)
            self.refresh_ui()
            Toast.show_message(self, f"{name} ditukar. Nikmatin ya!", "success")

        ConfirmOverlay.ask(self, "Tukar hadiah?", f"{name} seharga {cost} poin.",
                           ok_text="Tukar", on_ok=do)

    # ------------------------------------------------------------- theme
    def toggle_theme(self):
        dark = not self._is_dark()
        self._settings()["dark_mode"] = dark
        app = QtWidgets.QApplication.instance()
        if app:
            theme.apply_theme(app, dark)
        save_data(self.data)
        self.refresh_ui(animate=False)
        for w in self.findChildren(QtWidgets.QWidget):
            w.update()

    # ------------------------------------------------------------- admin
    def open_admin(self):
        if self.session_active:
            return
        from ui_overview import PINDialog, OverviewDialog
        dlg = PINDialog(self.data, parent=self)
        if dlg.exec_() == QtWidgets.QDialog.Accepted:
            od = OverviewDialog(self.data, parent=self)
            od.exec_()
            dm.normalize(self.data)
            self._minutes = self._initial_minutes()
            cur = self._settings().get("scene", "aurora")
            self.scene_combo.blockSignals(True)
            self.scene_combo.setCurrentIndex(max(0, self.scene_combo.findData(cur)))
            self.scene_combo.blockSignals(False)
            self._selected_task = None
            theme.apply_theme(QtWidgets.QApplication.instance(), self._is_dark())
            self.refresh_ui()
            for w in self.findChildren(QtWidgets.QWidget):
                w.update()

    # ------------------------------------------------------ focus session
    def start_focus(self):
        if self.session_active or FocusScreen is None:
            return
        t = self._selected_task
        if t is None or t.get("done"):
            Toast.show_message(self, "Pilih tugas yang belum selesai dulu ya.", "warning")
            return
        minutes = self._minutes
        self._locked_minutes = minutes
        self._session_task = t
        self._session_text = str(t.get("text", ""))
        self.remaining_seconds = minutes * 60
        self._finishing = False
        self._last_penalty = 0.0

        s = self._settings()
        scr = FocusScreen(self._session_text, minutes * 60,
                          scene=s.get("scene", "aurora"),
                          show_quotes=bool(s.get("show_quotes", True)),
                          penalty_points=self._penalty())
        scr.paused_toggled.connect(self._on_paused)
        scr.give_up_confirmed.connect(self._on_give_up)
        scr.left_focus.connect(self._on_left_focus)
        scr.finished_closing.connect(self._on_finished_closing)
        scr.scene_changed.connect(self._on_screen_scene)
        self.screen_widget = scr

        append_history(self.data, f"Mulai fokus: {self._session_text} ({minutes} menit)")
        save_data(self.data)
        self._update_start_state()
        self._refresh_selected_label()
        self._refresh_rewards()
        scr.start()
        scr.update_time(self.remaining_seconds)
        self.focus_timer.start(1000)

    def _tick(self):
        if not self.session_active or self._finishing:
            return
        if self.remaining_seconds > 0:
            self.remaining_seconds -= 1
        if self.screen_widget:
            self.screen_widget.update_time(self.remaining_seconds)
        total = (self._locked_minutes or 1) * 60
        self.ring.set_progress(1 - self.remaining_seconds / total, animate=False)
        m, sec = divmod(self.remaining_seconds, 60)
        self.ring.set_center_text(f"{m:02d}:{sec:02d}", "sisa fokus")
        if self.remaining_seconds <= 0:
            self.finish_focus()

    def finish_focus(self):
        if self._finishing:
            return
        self._finishing = True
        self.focus_timer.stop()
        mins = self._locked_minutes or self._minutes
        pts = mins * self._multiplier()
        self.data["points"] = int(self.data.get("points", 0)) + pts
        append_history(self.data, f"Selesai fokus ({mins} menit) +{pts} poin")
        record_session(self.data, self._session_text, mins, pts)  # juga save
        self.points_badge.set_points(int(self.data["points"]))
        if self.screen_widget:
            self.screen_widget.celebrate(pts)

    def _on_finished_closing(self):
        task = self._session_task
        self._end_session()
        Toast.show_message(self, "Sesi selesai. Mantap!", "success")
        if task is not None and not task.get("done"):
            def mark():
                task["done"] = True
                save_data(self.data)
                self._selected_task = None
                self.refresh_ui(animate=False)
            ConfirmOverlay.ask(self, "Tugasnya udah selesai?", str(task.get("text", "")),
                               ok_text="Udah", cancel_text="Belum", on_ok=mark)

    def _apply_penalty(self, reason):
        have = max(0, int(self.data.get("points", 0)))
        pen = min(self._penalty(), have)
        self.data["points"] = have - pen
        append_history(self.data, f"{reason} (-{pen} poin)" if pen else f"{reason} (poin sudah habis)")
        save_data(self.data)
        self.points_badge.set_points(int(self.data["points"]))
        self._refresh_activity()
        return pen

    def _on_left_focus(self):
        if not self.session_active or self._finishing:
            return
        now = time.monotonic()
        if now - self._last_penalty < 3.0:
            return
        self._last_penalty = now
        pen = self._apply_penalty("Keluar fokus!")
        if self.screen_widget:
            self.screen_widget.flash_penalty(pen)

    def _on_give_up(self):
        if not self.session_active or self._finishing:
            return
        self._apply_penalty("Menyerah")
        if self.screen_widget:
            self.screen_widget.shutdown()
        self._end_session()
        Toast.show_message(self, "Sesi dihentikan. Gapapa, coba lagi nanti.", "warning")

    def _on_paused(self, paused):
        if self._finishing:
            return
        if paused:
            self.focus_timer.stop()
        elif self.session_active:
            self.focus_timer.start(1000)

    def _on_screen_scene(self, sid):
        self._settings()["scene"] = sid
        i = self.scene_combo.findData(sid)
        if i >= 0:
            self.scene_combo.blockSignals(True)
            self.scene_combo.setCurrentIndex(i)
            self.scene_combo.blockSignals(False)
        save_data(self.data)

    def _end_session(self):
        self.focus_timer.stop()
        scr = self.screen_widget
        self.screen_widget = None
        self._locked_minutes = None
        self._session_task = None
        self._finishing = False
        if scr is not None:
            scr.deleteLater()
        self.refresh_ui(animate=False)
        self.raise_()
        self.activateWindow()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        # layar pendek: sembunyikan grafik mingguan supaya ring dan chip gak saling tindih
        if hasattr(self, "week_bars"):
            self.week_bars.setVisible(self.height() >= 720)

    def closeEvent(self, event):
        saving = getattr(QtGui.QGuiApplication, "isSavingSession", None)
        if self.session_active and saving is not None and saving():
            # shutdown / restart Windows: jangan blokir, simpan dan lepas sesi
            if self.screen_widget is not None:
                self.screen_widget.shutdown()
            self.focus_timer.stop()
            save_data(self.data)
            event.accept()
            return
        if self.session_active:
            event.ignore()
            Toast.show_message(self, "Sesi fokus masih jalan.", "warning")
            return
        save_data(self.data)
        event.accept()

