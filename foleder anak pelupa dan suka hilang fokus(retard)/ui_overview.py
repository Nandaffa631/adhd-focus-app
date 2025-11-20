# ui_overview.py - PIN-protected Overview dialog (admin)
from PyQt5 import QtWidgets
from data_manager import save_data, append_history, DEFAULT_DATA

class PINDialog(QtWidgets.QDialog):
    def __init__(self, data, parent=None):
        super().__init__(parent)
        self.data = data
        self.setWindowTitle("Masukkan PIN")
        self.setFixedSize(320,130)
        layout = QtWidgets.QVBoxLayout(self)
        layout.addWidget(QtWidgets.QLabel("Masukkan PIN admin:"))
        self.pin = QtWidgets.QLineEdit(); self.pin.setEchoMode(QtWidgets.QLineEdit.Password); layout.addWidget(self.pin)
        btn = QtWidgets.QPushButton("Masuk"); btn.clicked.connect(self.check); layout.addWidget(btn)
    def check(self):
        if self.pin.text().strip() == self.data.get("overview_pin","1234"):
            self.accept()
        else:
            QtWidgets.QMessageBox.warning(self, "PIN salah", "PIN tidak cocok")

class OverviewDialog(QtWidgets.QDialog):
    def __init__(self, data, parent=None):
        super().__init__(parent)
        self.data = data; self.setWindowTitle("Overview Mode"); self.setMinimumSize(640,480)
        layout = QtWidgets.QVBoxLayout(self)
        tabs = QtWidgets.QTabWidget(); layout.addWidget(tabs)
        # settings tab
        t1 = QtWidgets.QWidget(); f = QtWidgets.QFormLayout(t1)
        self.spin_focus = QtWidgets.QSpinBox(); self.spin_focus.setRange(10,120); self.spin_focus.setSingleStep(10); self.spin_focus.setValue(self.data.get("settings",{}).get("focus_min",25))
        f.addRow("Default durasi fokus (menit):", self.spin_focus)
        self.spin_focus_mult = QtWidgets.QSpinBox(); self.spin_focus_mult.setRange(1,10); self.spin_focus_mult.setValue(self.data.get("settings",{}).get("focus_multiplier",2))
        f.addRow("Multiplier poin fokus:", self.spin_focus_mult)
        self.spin_break_mult = QtWidgets.QSpinBox(); self.spin_break_mult.setRange(1,10); self.spin_break_mult.setValue(self.data.get("settings",{}).get("break_multiplier",3))
        f.addRow("Multiplier poin istirahat:", self.spin_break_mult)
        self.spin_pen = QtWidgets.QSpinBox(); self.spin_pen.setRange(1,100); self.spin_pen.setValue(self.data.get("penalty_points",5))
        f.addRow("Penalty points:", self.spin_pen)
        tabs.addTab(t1, "Settings")
        # manage tab
        t2 = QtWidgets.QWidget(); v2 = QtWidgets.QVBoxLayout(t2)
        v2.addWidget(QtWidgets.QLabel("Manage Tasks:")); self.lst_tasks = QtWidgets.QListWidget(); 
        for it in self.data.get("tasks",[]): self.lst_tasks.addItem(str(it)); v2.addWidget(self.lst_tasks)
        btn_rm = QtWidgets.QPushButton("Hapus task"); btn_rm.clicked.connect(self.rm_task); v2.addWidget(btn_rm)
        v2.addWidget(QtWidgets.QLabel("Manage Rewards:")); self.lst_rewards = QtWidgets.QListWidget()
        for r in self.data.get("rewards",[]): self.lst_rewards.addItem(f"{r['name']} — {r['cost']}"); v2.addWidget(self.lst_rewards)
        btn_rm_r = QtWidgets.QPushButton("Hapus reward"); btn_rm_r.clicked.connect(self.rm_reward); v2.addWidget(btn_rm_r)
        btn_add_r = QtWidgets.QPushButton("Tambah reward"); btn_add_r.clicked.connect(self.add_reward); v2.addWidget(btn_add_r)
        tabs.addTab(t2, "Manage")
        # history tab
        t3 = QtWidgets.QWidget(); v3 = QtWidgets.QVBoxLayout(t3); self.hist = QtWidgets.QTextEdit(); self.hist.setReadOnly(True)
        txt = "" 
        for h in self.data.get("history",[]): txt += f"{h}\n"
        self.hist.setPlainText(txt); v3.addWidget(self.hist); tabs.addTab(t3, "History")
        # bottom actions
        row = QtWidgets.QHBoxLayout(); btn_save = QtWidgets.QPushButton("Simpan"); btn_save.clicked.connect(self.save); row.addWidget(btn_save)
        btn_reset = QtWidgets.QPushButton("Reset data"); btn_reset.clicked.connect(self.reset); row.addWidget(btn_reset)
        btn_exit = QtWidgets.QPushButton("Keluar Aplikasi"); btn_exit.clicked.connect(self.exit_app); row.addWidget(btn_exit)
        layout.addLayout(row)
    def rm_task(self):
        idx = self.lst_tasks.currentRow()
        if idx < 0: return
        del self.data["tasks"][idx]; save_data(self.data); self.lst_tasks.takeItem(idx)
    def rm_reward(self):
        idx = self.lst_rewards.currentRow()
        if idx < 0: return
        del self.data["rewards"][idx]; save_data(self.data); self.lst_rewards.takeItem(idx)
    def add_reward(self):
        name, ok = QtWidgets.QInputDialog.getText(self, "Nama reward", "Masukkan nama reward:")
        if not ok or not name.strip(): return
        cost, ok2 = QtWidgets.QInputDialog.getInt(self, "Cost", "Masukkan poin:", min=1)
        if not ok2: return
        self.data.setdefault("rewards", []).append({"name": name.strip(), "cost": cost}); save_data(self.data); self.lst_rewards.addItem(f"{name.strip()} — {cost}")
    def save(self):
        self.data.setdefault("settings", {})["focus_min"] = self.spin_focus.value()
        self.data["penalty_points"] = self.spin_pen.value()
        self.data["settings"]["focus_multiplier"] = self.spin_focus_mult.value()
        self.data["settings"]["break_multiplier"] = self.spin_break_mult.value()
        save_data(self.data); QtWidgets.QMessageBox.information(self, "Sukses", "Pengaturan disimpan!")
    def reset(self):
        if QtWidgets.QMessageBox.question(self, "Reset", "Reset semua data?")==QtWidgets.QMessageBox.Yes:
            self.data.clear(); self.data.update(DEFAULT_DATA.copy()); save_data(self.data); QtWidgets.QMessageBox.information(self, "Reset", "Data direset!")
    def exit_app(self):
        if QtWidgets.QMessageBox.question(self, "Keluar", "Yakin ingin keluar aplikasi?")==QtWidgets.QMessageBox.Yes:
            QtWidgets.QApplication.quit()
