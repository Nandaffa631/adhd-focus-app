# ui_overview.py - dialog PIN admin + Panel admin (Overview), skin v2
import copy
import math

from PyQt5 import QtWidgets, QtCore
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QBrush, QColor, QFont

import data_manager as dm
from data_manager import save_data, append_history
from theme import current as theme_current
from widgets import Toast, ConfirmOverlay, StatTile, fade_in

_FALLBACK_SCENES = [("aurora", "Aurora"), ("stars", "Bintang"), ("breath", "Napas"),
                    ("rain", "Hujan"), ("waves", "Ombak"), ("minimal", "Minimal")]


def _fresh():
    fn = getattr(dm, "fresh_default", None)
    return fn() if fn else copy.deepcopy(dm.DEFAULT_DATA)


def _c(key, default="#888888"):
    try:
        return theme_current().get(key, default)
    except Exception:
        return default


def _int(value, default=0):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _settings(d):
    s = d.get("settings")
    if not isinstance(s, dict):
        s = {}
        d["settings"] = s
    return s


def _scene_options():
    # import malas: focus_screen mungkin belum siap saat dialog ini dibuat
    try:
        from focus_screen import SCENES
        return list(SCENES)
    except Exception:
        return list(_FALLBACK_SCENES)


def _clean_tasks_in_place(d):
    # v1 menyimpan tugas sebagai string; ubah ke dict supaya indeks list
    # selalu cocok dengan data["tasks"] saat hapus/centang.
    out = []
    for t in d.get("tasks") or []:
        if isinstance(t, dict):
            text = str(t.get("text", "")).strip()
            if text:
                out.append({"text": text, "done": bool(t.get("done", False))})
        else:
            text = str(t).strip()
            if text:
                out.append({"text": text, "done": False})
    d["tasks"] = out


def _clean_rewards_in_place(d):
    out = []
    for r in d.get("rewards") or []:
        if not isinstance(r, dict):
            continue
        name = str(r.get("name", "")).strip()
        if name:
            out.append({"name": name, "cost": max(1, _int(r.get("cost"), 1))})
    d["rewards"] = out


def _card():
    f = QtWidgets.QFrame()
    f.setObjectName("Card")
    return f


def _label(text, obj=None, wrap=False):
    lb = QtWidgets.QLabel(text)
    if obj:
        lb.setObjectName(obj)
    lb.setWordWrap(wrap)
    return lb


def _button(text, obj=None):
    b = QtWidgets.QPushButton(text)
    if obj:
        b.setObjectName(obj)
    b.setCursor(Qt.PointingHandCursor)
    return b


class PINDialog(QtWidgets.QDialog):
    def __init__(self, data, parent=None):
        super().__init__(parent)
        self.data = data
        self.setWindowTitle("Masuk admin")
        self.setModal(True)
        self.setMinimumWidth(380)
        self._shake_anim = None
        self._pin_base = None

        outer = QtWidgets.QVBoxLayout(self)
        outer.setContentsMargins(24, 24, 24, 24)

        card = _card()
        cl = QtWidgets.QVBoxLayout(card)
        cl.setContentsMargins(28, 26, 28, 26)
        cl.setSpacing(10)
        cl.addWidget(_label("ADMIN", "Kicker"))
        cl.addWidget(_label("Masukkan PIN", "H1"))
        cl.addWidget(_label("Area ini khusus untuk pengaturan aplikasi.", "Muted", wrap=True))
        cl.addSpacing(10)

        self.pin = QtWidgets.QLineEdit()
        self.pin.setEchoMode(QtWidgets.QLineEdit.Password)
        self.pin.setMaxLength(8)
        self.pin.setAlignment(Qt.AlignCenter)
        self.pin.setPlaceholderText("PIN")
        self.pin.setFixedHeight(56)
        # QSS di app menimpa setFont untuk ukuran/berat, jadi pakai QSS untuk itu
        # dan setFont hanya untuk letter-spacing (tidak ada di QSS).
        self.pin.setStyleSheet("font-size: 22px; font-weight: 700;")
        f = self.pin.font()
        f.setLetterSpacing(QFont.AbsoluteSpacing, 8)
        self.pin.setFont(f)
        self.pin.returnPressed.connect(self.check)
        cl.addWidget(self.pin)

        self.lbl_err = _label("", "Muted", wrap=True)
        self.lbl_err.setStyleSheet("color: %s;" % _c("danger", "#dc2626"))
        cl.addWidget(self.lbl_err)

        row = QtWidgets.QHBoxLayout()
        btn_cancel = _button("Batal", "Ghost")
        btn_cancel.clicked.connect(self.reject)
        btn_ok = _button("Masuk", "Primary")
        btn_ok.clicked.connect(self.check)
        row.addStretch(1)
        row.addWidget(btn_cancel)
        row.addWidget(btn_ok)
        cl.addLayout(row)

        outer.addWidget(card)
        self.pin.setFocus()
        fade_in(card, 220)

    def check(self):
        entered = self.pin.text().strip()
        expected = str(self.data.get("overview_pin", "1234"))
        if entered and entered == expected:
            self.accept()
            return
        self.lbl_err.setText("PIN belum cocok. Coba lagi ya.")
        self.pin.clear()
        self.pin.setFocus()
        self._shake()

    def _shake(self):
        # Animasi geser manual; posisi dasar disimpan supaya shake yang ditimpa
        # tidak menghanyutkan field dari tempatnya.
        running = (self._shake_anim is not None
                   and self._shake_anim.state() == QtCore.QAbstractAnimation.Running)
        if running:
            self._shake_anim.stop()
        else:
            self._pin_base = self.pin.pos()
        base = self._pin_base

        anim = QtCore.QVariantAnimation(self)
        anim.setDuration(380)
        anim.setStartValue(0.0)
        anim.setEndValue(1.0)

        def step(v):
            t = float(v)
            dx = math.sin(t * math.pi * 6) * 12 * (1.0 - t)
            self.pin.move(base.x() + int(round(dx)), base.y())

        def done():
            self.pin.move(base)

        anim.valueChanged.connect(step)
        anim.finished.connect(done)
        self._shake_anim = anim
        anim.start()


class OverviewDialog(QtWidgets.QDialog):
    def __init__(self, data, parent=None):
        super().__init__(parent)
        self.data = data
        _clean_tasks_in_place(self.data)
        _clean_rewards_in_place(self.data)

        self.setWindowTitle("Panel admin")
        self.resize(860, 700)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(14)

        head = QtWidgets.QVBoxLayout()
        head.setSpacing(2)
        head.addWidget(_label("ADMIN", "Kicker"))
        head.addWidget(_label("Panel admin", "H1"))
        head.addWidget(_label("Atur fokus, tugas, hadiah, dan riwayat.", "Muted"))
        root.addLayout(head)

        self.tabs = QtWidgets.QTabWidget()
        self.tabs.tabBar().setElideMode(Qt.ElideNone)
        self.tabs.addTab(self._build_settings_tab(), "Pengaturan")
        self.tabs.addTab(self._build_tasks_tab(), "Tugas dan Hadiah")
        self.tabs.addTab(self._build_history_tab(), "Riwayat")
        root.addWidget(self.tabs, 1)

        bar = QtWidgets.QHBoxLayout()
        btn_reset = _button("Reset data", "Danger")
        btn_reset.clicked.connect(self._ask_reset)
        btn_exit = _button("Keluar aplikasi", "Ghost")
        btn_exit.clicked.connect(self._ask_exit)
        btn_save = _button("Simpan", "Primary")
        btn_save.clicked.connect(self._save_settings)
        bar.addWidget(btn_reset)
        bar.addStretch(1)
        bar.addWidget(btn_exit)
        bar.addWidget(btn_save)
        root.addLayout(bar)

        self._populate()

    # ---------- builders ----------
    def _build_settings_tab(self):
        page = QtWidgets.QWidget()
        outer = QtWidgets.QVBoxLayout(page)
        outer.setContentsMargins(4, 16, 4, 4)
        outer.setSpacing(14)

        card = _card()
        form = QtWidgets.QFormLayout(card)
        form.setContentsMargins(24, 20, 24, 20)
        form.setHorizontalSpacing(28)
        form.setVerticalSpacing(14)

        self.spin_focus = QtWidgets.QSpinBox()
        self.spin_focus.setRange(5, 180)
        self.spin_focus.setSingleStep(5)
        self.spin_focus.setSuffix(" menit")
        self.spin_focus_mult = QtWidgets.QSpinBox()
        self.spin_focus_mult.setRange(1, 10)
        self.spin_focus_mult.setSuffix("x")
        self.spin_pen = QtWidgets.QSpinBox()
        self.spin_pen.setRange(1, 100)
        self.spin_pen.setSuffix(" poin")
        self.cmb_scene = QtWidgets.QComboBox()
        for sid, name in _scene_options():
            self.cmb_scene.addItem(str(name), str(sid))
        self.chk_quotes = QtWidgets.QCheckBox("Tampilkan kalimat motivasi di layar fokus")

        form.addRow("Default durasi fokus", self.spin_focus)
        form.addRow("Pengali poin fokus", self.spin_focus_mult)
        form.addRow("Penalti keluar fokus", self.spin_pen)
        form.addRow("Suasana default", self.cmb_scene)
        form.addRow("", self.chk_quotes)
        outer.addWidget(card)

        pin_card = _card()
        pl = QtWidgets.QVBoxLayout(pin_card)
        pl.setContentsMargins(24, 20, 24, 20)
        pl.setSpacing(10)
        pl.addWidget(_label("Ganti PIN admin", "H2"))
        pl.addWidget(_label("Kosongkan kalau tidak ingin mengganti. Minimal 4 karakter.", "Muted", wrap=True))
        pin_row = QtWidgets.QHBoxLayout()
        self.pin_new = QtWidgets.QLineEdit()
        self.pin_new.setEchoMode(QtWidgets.QLineEdit.Password)
        self.pin_new.setMaxLength(8)
        self.pin_new.setPlaceholderText("PIN baru")
        self.pin_confirm = QtWidgets.QLineEdit()
        self.pin_confirm.setEchoMode(QtWidgets.QLineEdit.Password)
        self.pin_confirm.setMaxLength(8)
        self.pin_confirm.setPlaceholderText("Ulangi PIN baru")
        pin_row.addWidget(self.pin_new)
        pin_row.addWidget(self.pin_confirm)
        pl.addLayout(pin_row)
        outer.addWidget(pin_card)
        outer.addStretch(1)
        return page

    @staticmethod
    def _tame_list(lst):
        lst.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        lst.setTextElideMode(Qt.ElideRight)
        lst.setWordWrap(True)

    def _build_tasks_tab(self):
        page = QtWidgets.QWidget()
        h = QtWidgets.QHBoxLayout(page)
        h.setContentsMargins(4, 16, 4, 4)
        h.setSpacing(16)

        # kiri: tugas
        left = _card()
        lv = QtWidgets.QVBoxLayout(left)
        lv.setContentsMargins(20, 18, 20, 18)
        lv.setSpacing(10)
        lv.addWidget(_label("TUGAS", "Kicker"))
        lv.addWidget(_label("Daftar tugas", "H2"))
        self.lbl_task_count = _label("", "Muted")
        lv.addWidget(self.lbl_task_count)

        add_row = QtWidgets.QHBoxLayout()
        self.task_input = QtWidgets.QLineEdit()
        self.task_input.setPlaceholderText("Tulis tugas baru, lalu Enter")
        self.task_input.returnPressed.connect(self._add_task)
        btn_add_task = _button("Tambah")
        btn_add_task.clicked.connect(self._add_task)
        add_row.addWidget(self.task_input, 1)
        add_row.addWidget(btn_add_task)
        lv.addLayout(add_row)

        self.lst_tasks = QtWidgets.QListWidget()
        self._tame_list(self.lst_tasks)
        self.lst_tasks.itemDoubleClicked.connect(lambda *_: self._toggle_task())
        lv.addWidget(self.lst_tasks, 1)

        task_btns = QtWidgets.QHBoxLayout()
        btn_toggle = _button("Tandai selesai", "Ghost")
        btn_toggle.clicked.connect(self._toggle_task)
        btn_del_task = _button("Hapus", "Danger")
        btn_del_task.clicked.connect(self._delete_task)
        btn_clear_done = _button("Hapus yang selesai", "Ghost")
        btn_clear_done.clicked.connect(self._ask_clear_done)
        task_btns.addWidget(btn_toggle)
        task_btns.addWidget(btn_del_task)
        task_btns.addStretch(1)
        task_btns.addWidget(btn_clear_done)
        lv.addLayout(task_btns)
        h.addWidget(left, 1)

        # kanan: reward
        right = _card()
        rv = QtWidgets.QVBoxLayout(right)
        rv.setContentsMargins(20, 18, 20, 18)
        rv.setSpacing(10)
        rv.addWidget(_label("HADIAH", "Kicker"))
        rv.addWidget(_label("Daftar hadiah", "H2"))

        self.lst_rewards = QtWidgets.QListWidget()
        self._tame_list(self.lst_rewards)
        self.lst_rewards.currentRowChanged.connect(self._on_reward_row)
        rv.addWidget(self.lst_rewards, 1)

        edit_row = QtWidgets.QHBoxLayout()
        self.spin_edit_cost = QtWidgets.QSpinBox()
        self.spin_edit_cost.setRange(1, 100000)
        self.spin_edit_cost.setSuffix(" poin")
        btn_cost = _button("Ubah harga", "Ghost")
        btn_cost.clicked.connect(self._change_reward_cost)
        btn_del_reward = _button("Hapus", "Danger")
        btn_del_reward.clicked.connect(self._delete_reward)
        edit_row.addWidget(self.spin_edit_cost)
        edit_row.addWidget(btn_cost)
        edit_row.addStretch(1)
        edit_row.addWidget(btn_del_reward)
        rv.addLayout(edit_row)

        rv.addWidget(_label("Tambah hadiah baru", "Muted"))
        add_reward = QtWidgets.QHBoxLayout()
        self.reward_name = QtWidgets.QLineEdit()
        self.reward_name.setPlaceholderText("Nama hadiah")
        self.reward_name.returnPressed.connect(self._add_reward)
        self.spin_reward_cost = QtWidgets.QSpinBox()
        self.spin_reward_cost.setRange(1, 100000)
        self.spin_reward_cost.setValue(100)
        self.spin_reward_cost.setSuffix(" poin")
        btn_add_reward = _button("Tambah")
        btn_add_reward.clicked.connect(self._add_reward)
        add_reward.addWidget(self.reward_name, 1)
        add_reward.addWidget(self.spin_reward_cost)
        add_reward.addWidget(btn_add_reward)
        rv.addLayout(add_reward)
        h.addWidget(right, 1)
        return page

    def _build_history_tab(self):
        page = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(page)
        v.setContentsMargins(4, 16, 4, 4)
        v.setSpacing(14)

        stats = QtWidgets.QHBoxLayout()
        stats.setSpacing(12)
        self.tile_points = StatTile("Poin sekarang", "0", "poin")
        self.tile_sessions = StatTile("Sesi fokus", "0", "total")
        self.tile_minutes = StatTile("Menit fokus", "0", "total")
        for t in (self.tile_points, self.tile_sessions, self.tile_minutes):
            stats.addWidget(t)
        v.addLayout(stats)

        adjust = _card()
        al = QtWidgets.QHBoxLayout(adjust)
        al.setContentsMargins(20, 14, 20, 14)
        al.setSpacing(10)
        al.addWidget(_label("Ubah poin manual", "H2"))
        al.addStretch(1)
        self.spin_points_delta = QtWidgets.QSpinBox()
        self.spin_points_delta.setRange(-100000, 100000)
        self.spin_points_delta.setSuffix(" poin")
        btn_adj = _button("Ubah poin")
        btn_adj.clicked.connect(self._adjust_points)
        al.addWidget(self.spin_points_delta)
        al.addWidget(btn_adj)
        v.addWidget(adjust)

        v.addWidget(_label("Riwayat (terbaru di atas)", "Muted"))
        self.hist = QtWidgets.QPlainTextEdit()
        self.hist.setReadOnly(True)
        v.addWidget(self.hist, 1)
        return page

    # ---------- refresh ----------
    def _populate(self):
        s = _settings(self.data)
        self.spin_focus.setValue(_int(s.get("focus_min"), 25))
        self.spin_focus_mult.setValue(_int(s.get("focus_multiplier"), 2))
        self.spin_pen.setValue(_int(self.data.get("penalty_points"), 5))
        idx = self.cmb_scene.findData(str(s.get("scene", "aurora")))
        self.cmb_scene.setCurrentIndex(max(0, idx))
        quotes = s.get("show_quotes", True)
        self.chk_quotes.setChecked(quotes if isinstance(quotes, bool) else True)
        self.pin_new.clear()
        self.pin_confirm.clear()
        self._refresh_tasks()
        self._refresh_rewards()
        self._refresh_history()

    def _refresh_tasks(self, select=None):
        tasks = self.data.get("tasks") or []
        keep = self.lst_tasks.currentRow() if select is None else select
        self.lst_tasks.blockSignals(True)
        self.lst_tasks.clear()
        faint = QBrush(QColor(_c("text_faint")))
        done_n = 0
        for t in tasks:
            done = bool(t.get("done"))
            done_n += 1 if done else 0
            item = QtWidgets.QListWidgetItem(("✓  " if done else "○  ") + str(t.get("text", "")))
            if done:
                item.setForeground(faint)
            self.lst_tasks.addItem(item)
        self.lst_tasks.blockSignals(False)
        if tasks:
            self.lst_tasks.setCurrentRow(min(max(keep, 0), len(tasks) - 1))
        self.lbl_task_count.setText("%d tugas · %d selesai" % (len(tasks), done_n))

    def _refresh_rewards(self, select=None):
        rewards = self.data.get("rewards") or []
        keep = self.lst_rewards.currentRow() if select is None else select
        self.lst_rewards.blockSignals(True)
        self.lst_rewards.clear()
        for r in rewards:
            self.lst_rewards.addItem("%s  ·  %d poin" % (r.get("name", ""), _int(r.get("cost"), 1)))
        self.lst_rewards.blockSignals(False)
        if rewards:
            row = min(max(keep, 0), len(rewards) - 1)
            self.lst_rewards.setCurrentRow(row)
            self._on_reward_row(row)
        else:
            self._on_reward_row(-1)

    def _refresh_history(self):
        hist = self.data.get("history") or []
        self.hist.setPlainText("\n".join(str(h) for h in reversed(hist)) or "Belum ada riwayat.")
        st = {}
        fn = getattr(dm, "get_stats", None)
        if fn:
            try:
                st = fn(self.data) or {}
            except Exception:
                st = {}
        sessions = self.data.get("sessions") or []
        total_sessions = _int(st.get("total_sessions"), len(sessions))
        total_minutes = _int(st.get("total_minutes"),
                             sum(_int(s.get("minutes"), 0) for s in sessions if isinstance(s, dict)))
        self.tile_points.set_value(str(_int(self.data.get("points"), 0)))
        self.tile_sessions.set_value(str(total_sessions))
        self.tile_minutes.set_value(str(total_minutes))

    def _on_reward_row(self, row):
        rewards = self.data.get("rewards") or []
        if 0 <= row < len(rewards):
            self.spin_edit_cost.setValue(min(100000, max(1, _int(rewards[row].get("cost"), 1))))

    # ---------- actions ----------
    def _save_settings(self):
        new_pin = self.pin_new.text().strip()
        confirm = self.pin_confirm.text().strip()
        if new_pin or confirm:
            if len(new_pin) < 4:
                Toast.show_message(self, "PIN minimal 4 karakter.", "warning")
                return
            if new_pin != confirm:
                Toast.show_message(self, "Konfirmasi PIN tidak cocok.", "warning")
                return
        s = _settings(self.data)
        s["focus_min"] = self.spin_focus.value()
        s["focus_multiplier"] = self.spin_focus_mult.value()
        s["scene"] = self.cmb_scene.currentData() or "aurora"
        s["show_quotes"] = self.chk_quotes.isChecked()
        self.data["penalty_points"] = self.spin_pen.value()
        if new_pin:
            self.data["overview_pin"] = new_pin
        save_data(self.data)
        self.pin_new.clear()
        self.pin_confirm.clear()
        Toast.show_message(self, "Pengaturan disimpan", "success")

    def _add_task(self):
        text = self.task_input.text().strip()
        if not text:
            return
        self.data.setdefault("tasks", []).append({"text": text, "done": False})
        save_data(self.data)
        self.task_input.clear()
        self._refresh_tasks(select=len(self.data["tasks"]) - 1)

    def _toggle_task(self):
        row = self.lst_tasks.currentRow()
        tasks = self.data.get("tasks") or []
        if not 0 <= row < len(tasks):
            Toast.show_message(self, "Pilih tugas dulu.", "warning")
            return
        tasks[row]["done"] = not tasks[row].get("done", False)
        save_data(self.data)
        self._refresh_tasks(select=row)

    def _delete_task(self):
        row = self.lst_tasks.currentRow()
        tasks = self.data.get("tasks") or []
        if not 0 <= row < len(tasks):
            Toast.show_message(self, "Pilih tugas dulu.", "warning")
            return
        del tasks[row]
        save_data(self.data)
        self._refresh_tasks(select=row)

    def _ask_clear_done(self):
        n = sum(1 for t in (self.data.get("tasks") or []) if t.get("done"))
        if n == 0:
            Toast.show_message(self, "Tidak ada tugas yang selesai.", "info")
            return
        ConfirmOverlay.ask(self, "Hapus tugas selesai?",
                           "%d tugas yang sudah selesai akan dihapus." % n,
                           ok_text="Hapus", danger=True, on_ok=self._do_clear_done)

    def _do_clear_done(self):
        self.data["tasks"] = [t for t in (self.data.get("tasks") or []) if not t.get("done")]
        save_data(self.data)
        self._refresh_tasks(select=0)
        Toast.show_message(self, "Tugas selesai dihapus", "success")

    def _add_reward(self):
        name = self.reward_name.text().strip()
        if not name:
            Toast.show_message(self, "Isi nama hadiah dulu.", "warning")
            return
        cost = self.spin_reward_cost.value()
        self.data.setdefault("rewards", []).append({"name": name, "cost": cost})
        save_data(self.data)
        self.reward_name.clear()
        self._refresh_rewards(select=len(self.data["rewards"]) - 1)

    def _change_reward_cost(self):
        row = self.lst_rewards.currentRow()
        rewards = self.data.get("rewards") or []
        if not 0 <= row < len(rewards):
            Toast.show_message(self, "Pilih hadiah dulu.", "warning")
            return
        rewards[row]["cost"] = self.spin_edit_cost.value()
        save_data(self.data)
        self._refresh_rewards(select=row)

    def _delete_reward(self):
        row = self.lst_rewards.currentRow()
        rewards = self.data.get("rewards") or []
        if not 0 <= row < len(rewards):
            Toast.show_message(self, "Pilih hadiah dulu.", "warning")
            return
        del rewards[row]
        save_data(self.data)
        self._refresh_rewards(select=row)

    def _adjust_points(self):
        delta = self.spin_points_delta.value()
        if delta == 0:
            Toast.show_message(self, "Isi jumlah poin dulu.", "warning")
            return
        old = _int(self.data.get("points"), 0)
        new = max(0, old + delta)
        self.data["points"] = new
        append_history(self.data, "Admin ubah poin %+d (%d → %d)" % (delta, old, new))
        save_data(self.data)
        self.spin_points_delta.setValue(0)
        self._refresh_history()
        Toast.show_message(self, "Poin jadi %d" % new, "success")

    def _ask_reset(self):
        ConfirmOverlay.ask(self, "Reset semua data?",
                           "Poin, tugas, hadiah, dan riwayat kembali ke awal. Tidak bisa dibatalkan.",
                           ok_text="Reset", danger=True, on_ok=self._do_reset)

    def _do_reset(self):
        # clear + update (bukan ganti objek) supaya referensi data di MainWindow tetap valid
        keep_dark = _settings(self.data).get("dark_mode", True)
        self.data.clear()
        self.data.update(_fresh())
        _settings(self.data)["dark_mode"] = keep_dark
        save_data(self.data)
        self._populate()
        Toast.show_message(self, "Data direset", "success")

    def _ask_exit(self):
        ConfirmOverlay.ask(self, "Keluar aplikasi?",
                           "Pengaturan yang belum disimpan akan hilang.",
                           ok_text="Keluar", danger=False,
                           on_ok=QtWidgets.QApplication.quit)
