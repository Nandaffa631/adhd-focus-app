# data_manager.py - load/save fokus data
import os, json
from datetime import datetime

DATA_FILE = "fokus_data.json"
DEFAULT_DATA = {
    "points": 0,
    "prestige": 0,
    "tasks": [],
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
        "dark_mode": False,
        "focus_multiplier": 2,
        "break_multiplier": 3
    },
    "history": [],
    "overview_pin": "1234",
    "penalty_points": 5
}

def timestamp():
    return datetime.now().strftime("%Y-%m-%d %H:%M")

def load_data():
    if not os.path.exists(DATA_FILE):
        save_data(DEFAULT_DATA.copy())
        return DEFAULT_DATA.copy()
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        save_data(DEFAULT_DATA.copy())
        return DEFAULT_DATA.copy()

def save_data(d):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(d, f, indent=2, ensure_ascii=False)

def append_history(d, action):
    d.setdefault("history", []).append(f"{timestamp()} — {action}")
    save_data(d)
