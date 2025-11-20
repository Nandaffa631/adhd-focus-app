# ui_timer.py - main window UI and timer logic
from PyQt5 import QtCore, QtGui, QtWidgets
from data_manager import save_data, append_history
from hardlock import FocusOverlay, enter_hard_lock, exit_hard_lock

class MainWindow(QtWidgets.QMainWindow):
    def __init__(self, data):
        super().__init__()
        self.data = data
        self.setWindowTitle("ADHD Focus (Modular)")
        self.hard_lock_active = False
        self.overlay = FocusOverlay(self)
        self.build_ui()
        self.installEventFilter(self)
        self.focus_timer = QtCore.QTimer(self)
        self.focus_timer.timeout.connect(self._tick)
        self.remaining_seconds = 0
        self.pause = False
        self.refresh_ui()

    def build_ui(self):
        c = QtWidgets.QWidget(); root = QtWidgets.QHBoxLayout(c)
        root.setContentsMargins(12,12,12,12); root.setSpacing(12)

        # left - tasks
        left = QtWidgets.QFrame(); left.setObjectName("Card"); left_layout = QtWidgets.QVBoxLayout(left)
        left_layout.addWidget(QtWidgets.QLabel("Daftar Tugas"))
        self.task_list = QtWidgets.QListWidget(); left_layout.addWidget(self.task_list)
        row = QtWidgets.QHBoxLayout()
        self.task_in = QtWidgets.QLineEdit()
        self.task_in.setPlaceholderText("Tulis tugas...")
        self.task_in.returnPressed.connect(self.add_task)
        row = QtWidgets.QHBoxLayout()
        self.task_in = QtWidgets.QLineEdit()
        self.task_in.setPlaceholderText("Tulis tugas...")
        self.task_in.returnPressed.connect(self.add_task)
        row.addWidget(self.task_in)
        btn = QtWidgets.QPushButton("Tambah")
        btn.clicked.connect(self.add_task)
        row.addWidget(btn)
        left_layout.addLayout(row)
        root.addWidget(left,3)

        # center - timer
        mid = QtWidgets.QFrame(); mid.setObjectName("Card"); mid_layout = QtWidgets.QVBoxLayout(mid); mid_layout.setAlignment(QtCore.Qt.AlignCenter)
        self.timer_label = QtWidgets.QLabel("00:00"); f = QtGui.QFont(); f.setPointSize(48); f.setBold(True); self.timer_label.setFont(f); mid_layout.addWidget(self.timer_label)
        # duration selector (10..120 step 10)
        self.combo_dur = QtWidgets.QComboBox(); 
        for m in range(10,121,10):
            self.combo_dur.addItem(f"{m} menit", m)
        mid_layout.addWidget(self.combo_dur)
        btns = QtWidgets.QHBoxLayout(); self.start_btn = QtWidgets.QPushButton("Mulai Fokus"); self.start_btn.clicked.connect(self.start_focus); btns.addWidget(self.start_btn)
        self.pause_btn = QtWidgets.QPushButton("Jeda"); self.pause_btn.clicked.connect(self.toggle_pause); btns.addWidget(self.pause_btn); mid_layout.addLayout(btns)
        self.point_label = QtWidgets.QLabel("Poin: 0"); mid_layout.addWidget(self.point_label)
        root.addWidget(mid,2)

        # right - rewards and controls
        right = QtWidgets.QFrame(); right.setObjectName("Card"); rlay = QtWidgets.QVBoxLayout(right)
        rlay.addWidget(QtWidgets.QLabel("Rewards"))
        self.reward_list = QtWidgets.QListWidget(); rlay.addWidget(self.reward_list)
        redeem = QtWidgets.QPushButton("Redeem"); redeem.clicked.connect(self.redeem); rlay.addWidget(redeem)
        rlay.addStretch(1)
        ctrl = QtWidgets.QHBoxLayout()
        self.overview_btn = QtWidgets.QPushButton("Overview Mode (PIN)"); self.overview_btn.clicked.connect(lambda: QtWidgets.QApplication.instance().postEvent(self, QtCore.QEvent(1001))); ctrl.addWidget(self.overview_btn)
        self.theme_btn = QtWidgets.QPushButton("Toggle Tema"); self.theme_btn.setCheckable(True); self.theme_btn.clicked.connect(self.toggle_theme); ctrl.addWidget(self.theme_btn)
        rlay.addLayout(ctrl)
        root.addWidget(right,2)

        self.setCentralWidget(c)

    def refresh_ui(self):
        self.task_list.clear()
        for t in self.data.get("tasks", []): self.task_list.addItem(str(t))
        self.reward_list.clear()
        for r in self.data.get("rewards", []): self.reward_list.addItem(f"{r['name']} — {r['cost']} pts")
        self.point_label.setText(f"Poin: {self.data.get('points',0)}")
        try: self.theme_btn.setChecked(self.data.get("settings", {}).get("dark_mode", False))
        except: pass

    def add_task(self):
        text = self.task_in.text().strip()
        if not text: return
        self.data.setdefault("tasks", []).append(text); save_data(self.data); self.task_in.clear(); self.refresh_ui()

    def redeem(self):
        idx = self.reward_list.currentRow()
        if idx < 0: return
        r = self.data["rewards"][idx]
        cost = r["cost"]
        if self.data.get("points",0) < cost:
            QtWidgets.QMessageBox.warning(self, "Poin kurang", "Poin tidak cukup")
            return
        if QtWidgets.QMessageBox.question(self, "Konfirmasi", f"Tukar {r['name']}?") == QtWidgets.QMessageBox.Yes:
            self.data["points"] = max(0, self.data.get("points",0) - cost)
            append_history(self.data, f"Redeem {r['name']} (-{cost} pts)")
            save_data(self.data); self.refresh_ui(); QtWidgets.QMessageBox.information(self, "Sukses", "Reward ditukar.")

    def toggle_theme(self):
        is_dark = self.theme_btn.isChecked()
        self.data.setdefault("settings", {})["dark_mode"] = bool(is_dark)
        app = QtWidgets.QApplication.instance()
        if app:
            from themes import DARK_QSS, LIGHT_QSS
            app.setStyleSheet(DARK_QSS if is_dark else LIGHT_QSS)
        save_data(self.data)

    def event(self, e):
        if e.type() == 1001:
            # open overview PIN dialog
            from ui_overview import PINDialog, OverviewDialog
            dlg = PINDialog(self.data, parent=self)
            if dlg.exec_() == QtWidgets.QDialog.Accepted:
                od = OverviewDialog(self.data, parent=self); od.exec_(); self.refresh_ui()
            return True
        return super().event(e)

    # ---------------- timer/hardlock logic ----------------
    def start_focus(self):
        # wajib memilih tugas
        idx = self.task_list.currentRow()
        if idx < 0:
            QtWidgets.QMessageBox.warning(self, "Pilih Tugas", "Pilih salah satu tugas dahulu.")
            return

        selected_task = self.data["tasks"][idx]

        try:
            minutes = int(self.combo_dur.currentData())
        except Exception:
            minutes = self.data.get("settings", {}).get("focus_min", 25)

        self.remaining_seconds = minutes * 60

        enter_hard_lock(self)

        append_history(self.data, f"Mulai fokus: {selected_task} ({minutes} menit)")
        save_data(self.data)

        self.focus_timer.start(1000)
        self.refresh_ui()
    
    
    def _tick(self):
        if self.remaining_seconds <= 0:
            self.finish_focus(); return
        self.remaining_seconds -= 1
        m = self.remaining_seconds // 60; s = self.remaining_seconds % 60
        self.timer_label.setText(f"{m:02}:{s:02}")

    def finish_focus(self):
        self.focus_timer.stop()
        # calc points using multiplier from settings
        mins = int(self.combo_dur.currentData())
        mult = int(self.data.get("settings", {}).get("focus_multiplier", 2))
        pts = mins * mult
        self.data["points"] = self.data.get("points",0) + pts
        append_history(self.data, f"Selesai fokus ({mins} menit) +{pts} pts")
        save_data(self.data)
        exit_hard_lock(self)
        self.refresh_ui()

    def toggle_pause(self):
        if self.focus_timer.isActive():
            self.focus_timer.stop(); self.pause_btn.setText("Lanjutkan")
        else:
            if self.remaining_seconds > 0:
                self.focus_timer.start(1000); self.pause_btn.setText("Jeda")

    def eventFilter(self, obj, event):
        if event.type() == QtCore.QEvent.WindowDeactivate and self.hard_lock_active:
            pen = int(self.data.get("penalty_points", 5))
            self.data["points"] = max(0, self.data.get("points",0) - pen)
            append_history(self.data, f"Keluar fokus! (-{pen} pts)")
            save_data(self.data)
            self.overlay.show_overlay()
            QtWidgets.QMessageBox.warning(self, "Tetap Fokus!", f"Keluar dari sesi fokus! -{pen} pts")
            QtCore.QTimer.singleShot(200, self.overlay.hide_overlay)
            self.raise_(); self.activateWindow(); self.showFullScreen()
        return super().eventFilter(obj, event)
