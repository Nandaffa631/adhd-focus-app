# data_manager.py - load/save fokus data
# Data disimpan di folder config standar per-OS (bukan lagi di sebelah script/exe),
# supaya konsisten antara Windows & Linux dan gak tergantung dari folder mana
# aplikasinya dijalankan.
#
# v2: tugas jadi dict {"text", "done"} (v1 string tetap dibaca), ada riwayat sesi
# ("sessions") buat statistik, dan save dibuat atomic supaya file gak rusak
# kalau app crash di tengah nulis.
import os
import sys
import re
import json
import copy
import time
import shutil
from datetime import datetime, timedelta

APP_NAME = "FokusApp"
DATA_FILENAME = "fokus_data.json"
ERROR_LOG_FILENAME = "error.log"
DAY_FORMAT = "%Y-%m-%d"


def get_data_dir():
    """Folder tempat data user disimpan, mengikuti konvensi tiap OS:
    - Windows : %APPDATA%\\FokusApp
    - macOS   : ~/Library/Application Support/FokusApp
    - Linux   : $XDG_DATA_HOME/FokusApp atau ~/.local/share/FokusApp
    """
    if sys.platform.startswith("win"):
        base = os.environ.get("APPDATA") or os.path.expanduser("~")
    elif sys.platform == "darwin":
        base = os.path.expanduser("~/Library/Application Support")
    else:
        base = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")

    path = os.path.join(base, APP_NAME)
    try:
        os.makedirs(path, exist_ok=True)
    except Exception:
        # fallback kalau folder standar somehow gak bisa dibuat (permission, dll)
        path = os.path.dirname(os.path.abspath(__file__))
    return path


DATA_FILE = os.path.join(get_data_dir(), DATA_FILENAME)

DEFAULT_DATA = {
    "points": 0,
    "prestige": 0,
    "tasks": [],                 # list of {"text": str, "done": bool}
    "sessions": [],              # list of {"date", "time", "task", "minutes", "points"}
    "rewards": [
        {"name": "Istirahat 15 menit", "cost": 100},
        {"name": "Main game 15 menit", "cost": 150},
        {"name": "Snack spesial", "cost": 200}
    ],
    "settings": {
        "focus_min": 25,
        "short_break_min": 5,
        "long_break_min": 15,
        "sessions_until_long_break": 4,
        "dark_mode": True,
        "focus_multiplier": 2,
        "break_multiplier": 3,
        "scene": "aurora",
        "show_quotes": True,
    },
    "history": [],
    "overview_pin": "1234",
    "penalty_points": 5
}


def fresh_default():
    # deepcopy, bukan .copy(): nested list/dict di DEFAULT_DATA gak boleh ikut
    # ke-mutate oleh data user (bug v1).
    return copy.deepcopy(DEFAULT_DATA)


def _legacy_path():
    """Lokasi lama (versi sebelumnya): fokus_data.json di sebelah main.py / main.exe."""
    if getattr(sys, "frozen", False):
        base = os.path.dirname(sys.executable)
    else:
        base = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base, DATA_FILENAME)


def _migrate_legacy_if_needed():
    """Kalau user upgrade dari versi lama yang nyimpen data di sebelah exe/script,
    pindahin otomatis ke folder config baru sekali saja, biar poin & history lama
    gak ilang."""
    if os.path.exists(DATA_FILE):
        return
    legacy = _legacy_path()
    if legacy != DATA_FILE and os.path.exists(legacy):
        try:
            shutil.copy2(legacy, DATA_FILE)
        except Exception:
            pass


def timestamp():
    return datetime.now().strftime("%Y-%m-%d %H:%M")


def today_str():
    return datetime.now().strftime(DAY_FORMAT)


def _log_error(msg):
    try:
        path = os.path.join(get_data_dir(), ERROR_LOG_FILENAME)
        with open(path, "a", encoding="utf-8") as f:
            f.write(f"{datetime.now().strftime('%Y-%m-%d %H:%M:%S')} {msg}\n")
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Normalisasi: dipakai waktu load dan juga bisa dipanggil ulang dari UI.
# Prinsip: nilai yang sudah ada dibiarkan, hanya key yang hilang diisi default
# dan tipe yang rusak (mis. "points": "abc") dibetulkan.
# ---------------------------------------------------------------------------

def _to_int(value, default):
    if isinstance(value, bool):
        return default
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        if value != value or value in (float("inf"), float("-inf")):
            return default
        return int(value)
    if isinstance(value, str):
        try:
            return int(value.strip())
        except ValueError:
            return default
    return default


def _to_bool(value, default):
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        v = value.strip().lower()
        if v in ("true", "1", "ya", "yes", "on"):
            return True
        if v in ("false", "0", "tidak", "no", "off", ""):
            return False
        return default
    if isinstance(value, (int, float)):
        return bool(value)
    return default


def _coerce_scalar(value, default):
    """Balikin value kalau tipenya cocok dengan default; selain itu pakai default."""
    if isinstance(default, bool):
        return _to_bool(value, default)
    if isinstance(default, int):
        # semua angka di app ini (poin, menit, biaya, pengali) gak boleh negatif
        return max(0, _to_int(value, default))
    if isinstance(default, str):
        if isinstance(value, str):
            return value
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            # PIN yang kebetulan ketulis angka di JSON jangan jadi default
            return str(value)
        return default
    return value


def _fill(target, default):
    for key, dval in default.items():
        if key not in target:
            target[key] = copy.deepcopy(dval)
            continue
        val = target[key]
        if isinstance(dval, dict):
            if isinstance(val, dict):
                _fill(val, dval)  # settings lama tetap punya key baru
            else:
                target[key] = copy.deepcopy(dval)
        elif isinstance(dval, list):
            if not isinstance(val, list):
                target[key] = copy.deepcopy(dval)
        else:
            target[key] = _coerce_scalar(val, dval)


def _parse_day(value):
    if not isinstance(value, str):
        return None
    try:
        return datetime.strptime(value, DAY_FORMAT).date()
    except ValueError:
        return None


def _clean_tasks(items):
    out = []
    for it in items:
        if isinstance(it, str):
            entry = {"text": it}
        elif isinstance(it, dict):
            entry = dict(it)  # v1 string & dict tasks: simpan key ekstra juga
        else:
            continue
        text = entry.get("text", "")
        if text is None:
            text = ""
        text = str(text).strip()
        if not text:
            continue
        entry["text"] = text
        entry["done"] = _to_bool(entry.get("done", False), False)
        out.append(entry)
    return out


def _clean_rewards(items):
    out = []
    for it in items:
        if isinstance(it, str):
            entry = {"name": it, "cost": 100}
        elif isinstance(it, dict):
            entry = dict(it)
        else:
            continue
        name = entry.get("name")
        name = "" if name is None else str(name).strip()
        entry["name"] = name or "Hadiah"
        entry["cost"] = max(1, _to_int(entry.get("cost"), 100))
        out.append(entry)
    return out


def _clean_sessions(items):
    out = []
    for it in items:
        if not isinstance(it, dict):
            continue
        if _parse_day(it.get("date")) is None:
            continue  # tanpa tanggal valid gak bisa dihitung di statistik
        entry = dict(it)
        entry["time"] = "" if it.get("time") is None else str(it.get("time"))
        entry["task"] = "" if it.get("task") is None else str(it.get("task"))
        entry["minutes"] = max(0, _to_int(it.get("minutes"), 0))
        entry["points"] = max(0, _to_int(it.get("points"), 0))
        out.append(entry)
    return out


def _clean_history(items):
    return [str(x) for x in items if x is not None]


_HIST_DONE = re.compile(
    r"^(\d{4}-\d{2}-\d{2}) (\d{2}:\d{2}) .*?Selesai fokus \((\d+) menit\) \+(\d+)")


def _sessions_from_history(history):
    """Data v1 cuma punya log teks; bangun ulang daftar sesi dari baris
    'Selesai fokus (N menit) +P pts' supaya statistik & streak gak mulai dari nol."""
    out = []
    for line in history:
        m = _HIST_DONE.match(str(line))
        if m:
            out.append({"date": m.group(1), "time": m.group(2), "task": "",
                        "minutes": int(m.group(3)), "points": int(m.group(4))})
    return out


def normalize(d):
    """Lengkapi dict data sesuai DEFAULT_DATA (in place) dan kembalikan d.
    Data v1 (tugas string, tanpa key 'sessions') tetap kebaca. Input yang
    bukan dict dianggap rusak -> dikembalikan fresh_default()."""
    if not isinstance(d, dict):
        return fresh_default()
    backfill = "sessions" not in d
    _fill(d, DEFAULT_DATA)
    if backfill and isinstance(d.get("history"), list):
        d["sessions"] = _sessions_from_history(d["history"])
    d["tasks"] = _clean_tasks(d["tasks"])
    d["rewards"] = _clean_rewards(d["rewards"])
    d["sessions"] = _clean_sessions(d["sessions"])
    d["history"] = _clean_history(d["history"])
    return d


# ---------------------------------------------------------------------------
# Load / save
# ---------------------------------------------------------------------------

def _quarantine_corrupt(reason):
    """Pindahkan file rusak ke samping supaya datanya gak hilang begitu saja."""
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup = os.path.join(os.path.dirname(DATA_FILE), f"fokus_data.corrupt-{stamp}.json")
    try:
        os.replace(DATA_FILE, backup)
        _log_error(f"file data rusak ({reason}), dipindah ke {backup}")
    except Exception as e:
        _log_error(f"gagal memindahkan file data rusak ({reason}): {e}")


def load_data():
    _migrate_legacy_if_needed()
    if not os.path.exists(DATA_FILE):
        d = fresh_default()
        save_data(d)
        return d
    try:
        with open(DATA_FILE, "r", encoding="utf-8-sig") as f:
            raw = json.load(f)
        if not isinstance(raw, dict):
            raise ValueError("root JSON bukan object")
    except Exception as e:
        _quarantine_corrupt(str(e))
        d = fresh_default()
        save_data(d)
        return d

    original = copy.deepcopy(raw)
    d = normalize(raw)
    if d != original:
        # cuma nulis ulang kalau memang ada yang ditambah/dibetulkan (migrasi v1 -> v2)
        save_data(d)
    return d


def save_data(d):
    """Tulis atomic: ke file .tmp dulu, baru os.replace. Gak pernah raise;
    kegagalan dicatat ke error.log dan fungsi balikin False."""
    path = DATA_FILE
    tmp = path + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(d, f, indent=2, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        last_err = None
        # Windows kadang nahan file (antivirus/indexer) sebentar -> retry singkat
        for attempt in range(3):
            try:
                os.replace(tmp, path)
                return True
            except OSError as e:
                last_err = e
                time.sleep(0.05 * (attempt + 1))
        raise last_err
    except Exception as e:
        _log_error(f"gagal menyimpan data: {e}")
        try:
            if os.path.exists(tmp):
                os.remove(tmp)
        except Exception:
            pass
        return False


def append_history(d, action):
    hist = d.get("history")
    if not isinstance(hist, list):
        hist = []
        d["history"] = hist
    hist.append(f"{timestamp()} — {action}")
    save_data(d)


def record_session(d, task_text, minutes, points):
    """Catat satu sesi fokus yang sudah selesai. Poin TIDAK ditambahkan ke
    d["points"] di sini (biar gak double-count dengan logic MainWindow);
    kolom points hanya dicatat sebagai riwayat."""
    now = datetime.now()
    entry = {
        "date": now.strftime(DAY_FORMAT),
        "time": now.strftime("%H:%M"),
        "task": "" if task_text is None else str(task_text),
        "minutes": max(0, _to_int(minutes, 0)),
        "points": max(0, _to_int(points, 0)),
    }
    sessions = d.get("sessions")
    if not isinstance(sessions, list):
        sessions = []
        d["sessions"] = sessions
    sessions.append(entry)
    save_data(d)
    return entry


def get_stats(d):
    """Statistik buat dashboard. Streak = hari berurutan yang berakhir hari ini
    atau kemarin (kalau hari ini belum ada sesi), dengan minimal 1 sesi per hari."""
    today = datetime.now().date()
    yesterday = today - timedelta(days=1)

    sessions = d.get("sessions") if isinstance(d, dict) else None
    if not isinstance(sessions, list):
        sessions = []

    per_day = {}  # date -> [minutes, count]
    total_minutes = 0
    total_sessions = 0
    for s in sessions:
        if not isinstance(s, dict):
            continue
        day = _parse_day(s.get("date"))
        if day is None:
            continue
        minutes = max(0, _to_int(s.get("minutes"), 0))
        slot = per_day.setdefault(day, [0, 0])
        slot[0] += minutes
        slot[1] += 1
        total_minutes += minutes
        total_sessions += 1

    def _count(day):
        return per_day.get(day, [0, 0])[1]

    if _count(today) > 0:
        cursor = today
    elif _count(yesterday) > 0:
        cursor = yesterday
    else:
        cursor = None

    streak = 0
    while cursor is not None and _count(cursor) > 0:
        streak += 1
        cursor -= timedelta(days=1)

    week = [per_day.get(today - timedelta(days=6 - i), [0, 0])[0] for i in range(7)]

    return {
        "today_minutes": per_day.get(today, [0, 0])[0],
        "today_sessions": _count(today),
        "total_minutes": total_minutes,
        "total_sessions": total_sessions,
        "streak_days": streak,
        "week": week,
    }
