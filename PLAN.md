# Fokus App v2 — Redesign Plan & Interface Spec

Stack stays **Python 3.13 + PyQt5 5.15** (cross-platform, existing PyInstaller build). No new
dependencies, no external assets: every visual is painted with QPainter so the single-file
exe keeps working. UI language stays **Indonesian** (casual but clean).

## Goals
1. Modern, calm, ADHD-friendly look (low clutter, big clear primary action, soft colors,
   satisfying feedback, no harsh pop-up spam).
2. Pressing **Mulai Fokus** opens a full-screen animated **"screensaver" focus screen** instead
   of a black window: animated scene + big drifting clock + progress ring + current task +
   rotating motivational lines. Controls auto-hide; cursor hides when idle.
3. Fix real bugs found in v1:
   - Entering fullscreen fires `WindowDeactivate` immediately → instant bogus `-5 pts`
     (visible in user history: "Mulai fokus" then "Keluar fokus" the same minute).
     → 2.5 s grace period + only the focus screen watches deactivation.
   - `DEFAULT_DATA.copy()` is shallow → reset/new file shares nested lists with the
     constant and mutates it. → `copy.deepcopy`.
   - `save_data` writes in place → crash mid-write corrupts the file. → atomic write.
   - High-DPI attributes are set *after* `QApplication` is created (no effect).
   - `QMessageBox` inside the deactivate handler caused re-entrancy; v2 uses in-scene
     overlays/toasts instead.
4. Keep all existing behaviour: points, multiplier, penalty, rewards, PIN admin overview,
   history, data location + legacy migration, Windows/Linux build.

## File ownership (one agent per file group — never edit another group's files)
| Group | Files | Model |
|---|---|---|
| A design system | `theme.py`, `widgets.py` | sonnet |
| B focus screen  | `focus_screen.py` | sonnet |
| C data          | `data_manager.py` | haiku |
| D admin dialog  | `ui_overview.py` | haiku |
| E main window   | `ui_timer.py`, `main.py`, delete `themes.py` + `hardlock.py`, update `main.spec`, `CHANGES.md`, `README.md` | sonnet (after A–D) |

---
## C. `data_manager.py`
Keep: `APP_NAME`, `DATA_FILENAME`, `get_data_dir()`, `DATA_FILE`, `_legacy_path()`,
`_migrate_legacy_if_needed()`, `timestamp()`, `append_history(d, action)` (string entries
`"YYYY-MM-DD HH:MM — action"`, keep format).

`DEFAULT_DATA` gains:
```python
"tasks": [],                     # list of {"text": str, "done": bool}
"sessions": [],                  # list of {"date": "YYYY-MM-DD", "time": "HH:MM", "task": str, "minutes": int, "points": int}
"settings": { ...existing..., "dark_mode": True, "scene": "aurora", "show_quotes": True }
```
(`dark_mode` default becomes True.)

New / changed functions:
- `fresh_default() -> dict` — `copy.deepcopy(DEFAULT_DATA)`.
- `normalize(d) -> dict` — in place + returns d. Fills every missing key recursively from
  defaults (never overwrites existing values). Converts legacy string tasks to
  `{"text": s, "done": False}`. Drops tasks with empty text. Ensures `rewards` items have
  `name`(str) & `cost`(int ≥1). Ensures `points` is int ≥0.
- `load_data()` — migrate legacy, load, `normalize`, save if changed; on missing/corrupt file:
  if corrupt, rename it to `fokus_data.corrupt-<timestamp>.json` (don't lose it), then
  start from `fresh_default()`.
- `save_data(d)` — atomic: write `DATA_FILE + ".tmp"` then `os.replace`. Never raises
  (log to `get_data_dir()/error.log`).
- `record_session(d, task_text, minutes, points)` — append to `d["sessions"]`, save.
- `get_stats(d) -> dict` keys: `today_minutes`, `today_sessions`, `total_minutes`,
  `total_sessions`, `streak_days` (consecutive calendar days ending today **or yesterday**
  with ≥1 session), `week` (list of 7 ints: minutes per day, oldest→today).
- `today_str()`.

## A. `theme.py` + `widgets.py`
### theme.py
```python
DARK  = {...}; LIGHT = {...}     # palette dicts, keys below
def palette(dark: bool) -> dict
def build_qss(p: dict) -> str
def apply_theme(app, dark: bool) -> dict   # sets app stylesheet + QPalette, returns palette
def current() -> dict                      # last applied palette (default DARK)
FONT_STACK = "'Segoe UI Variable Display', 'Segoe UI', 'Inter', 'Ubuntu', 'Noto Sans', 'Cantarell', sans-serif"
```
Palette keys (all `#rrggbb` strings): `bg`, `bg_alt` (slightly different, for gradients),
`surface`, `surface_hi` (hover/raised), `border`, `text`, `text_dim`, `text_faint`,
`accent`, `accent_2` (gradient partner), `accent_text` (text on accent), `success`,
`warning`, `danger`, `gold` (points).
Dark: deep navy/ink (`bg` ≈ `#0f1117`, `surface` ≈ `#171a23`), accent violet→cyan
(`#8b5cf6` → `#22d3ee`). Light: soft off-white (`#f4f5fa`), white surfaces, same accents
slightly deeper. Contrast ≥ 4.5:1 for text.

QSS must style: QWidget base (font 14px), `QFrame#Card` (surface, 16px radius, 1px border),
`QLabel#H1` (26px 700), `QLabel#H2` (16px 600), `QLabel#Muted` (text_dim, 12px),
`QLabel#Kicker` (11px uppercase-ish, letter-spacing, text_faint),
`QPushButton` default (surface_hi, 10px radius, padding 8px 14px),
`QPushButton#Primary` (qlineargradient accent→accent_2, accent_text, 700, radius 14px,
padding 14px 28px, font 16px; hover lighter; disabled faded),
`QPushButton#Ghost` (transparent, border, hover surface_hi),
`QPushButton#Danger`, `QPushButton#Chip` (checkable pill, radius 15px, checked = accent bg),
`QPushButton#Icon` (square 36px, transparent, radius 10px),
QLineEdit/QSpinBox/QComboBox/QTextEdit/QPlainTextEdit (surface_hi, radius 10px, focus border accent),
QListWidget (transparent, no border, items radius 10px padding 10px, hover surface_hi,
selected accent at ~25% alpha with text color),
QCheckBox indicator (rounded 6px, checked accent),
QScrollBar vertical/horizontal (thin 8px, rounded handle, no arrows),
QTabWidget/QTabBar (pill tabs), QToolTip, QMessageBox/QDialog background, QProgressBar
(thin 6px rounded, chunk gradient accent).

### widgets.py
```python
class ProgressRing(QWidget):
    # painted ring: track (border color) + gradient arc accent→accent_2 with round caps, soft glow.
    def __init__(self, parent=None, thickness=14)
    def set_progress(self, value: float, animate=True)   # 0..1, QPropertyAnimation 400ms OutCubic
    def set_center_text(self, big: str, small: str = "")  # big = "25:00", small = "menit fokus"
    def set_colors(self, track, c1, c2, text, text_dim)
    sizeHint 280x280, keeps square, big text scales with size

class Toast(QWidget):
    # in-window pill notification bottom-center of parent, fade+slide in, auto hide.
    @staticmethod
    def show_message(parent: QWidget, text: str, kind: str = "info", ms: int = 2600)
    # kind in info|success|warning|danger → left color dot + border tint. Stacks if several.

class StatTile(QFrame):   # objectName "Card"
    def __init__(self, label: str, value: str = "0", sub: str = "", parent=None)
    def set_value(self, value: str, sub: str = None)

class PointsBadge(QWidget):
    # gold coin dot + animated number count-up/down (QVariantAnimation 600ms), pill bg.
    def set_points(self, value: int, animate=True)

class WeekBars(QWidget):
    # 7 tiny rounded bars (minutes/day), today highlighted accent, labels S S R K J S M optional.
    def set_values(self, values: list[int])

class ConfirmOverlay(QWidget):
    # in-window modal card over a dimmed parent (replaces QMessageBox for nicer UX).
    # signals: accepted(), rejected()
    @staticmethod
    def ask(parent, title, text, ok_text="Ya", cancel_text="Batal", danger=False,
            on_ok=None, on_cancel=None) -> "ConfirmOverlay"
    # Esc = cancel, Enter = ok. Fade in. Covers parent rect, resizes with it.

def fade_in(widget, ms=250)          # helper using QGraphicsOpacityEffect
def color_alpha(hex_str, alpha: int) -> QColor
```
All widgets read colors from `theme.current()` at paint time so theme toggling works
(call `update()` after toggle).

## B. `focus_screen.py` — the "screensaver"
```python
SCENES = [("aurora","Aurora"), ("stars","Bintang"), ("breath","Napas"),
          ("rain","Hujan"), ("waves","Ombak"), ("minimal","Minimal")]

class FocusScreen(QWidget):
    paused_toggled = pyqtSignal(bool)        # user pressed pause/resume (True = now paused)
    give_up_confirmed = pyqtSignal()         # user confirmed giving up
    left_focus = pyqtSignal()                # window lost activation while locked (after grace)
    finished_closing = pyqtSignal()          # celebration done, screen closed itself
    scene_changed = pyqtSignal(str)          # user cycled scene (persist it)

    def __init__(self, task_text: str, total_seconds: int, scene: str = "aurora",
                 show_quotes: bool = True, penalty_points: int = 5)
    def start(self)                          # showFullScreen, stay-on-top, raise, activate, begin anim; grace 2.5 s
    def update_time(self, remaining: int)    # called every second by MainWindow
    def set_paused(self, paused: bool)
    def flash_penalty(self, pen: int)        # red vignette pulse + "-5 poin · tetap di sini ya" text; re-raise/activate
    def celebrate(self, points: int)         # confetti burst + "Sesi selesai! +N poin", stops locking,
                                             # closes after 4 s or on click/key → emit finished_closing
    def shutdown(self)                       # stop timers, drop stay-on-top, close (no signals)
```
Rendering: one `QTimer` at ~33 ms driving `update()`; `paintEvent` draws scene background,
then HUD. Use time-based animation (`QElapsedTimer`), not frame counts. Pre-generate particle
arrays in `__init__`/`resizeEvent`. Must stay smooth on a laptop iGPU: cap particles
(stars ≤ 220, rain ≤ 160, confetti ≤ 160), use `QRadialGradient` blobs rather than per-pixel work.

Scenes:
- **aurora**: 4–5 big soft radial-gradient blobs (violet, cyan, pink, blue) drifting on
  slow Lissajous paths over a near-black bg, composition Plus/Screen, plus faint grain stars.
- **stars**: parallax starfield drifting slowly sideways + occasional shooting star, twinkle.
- **breath**: centered orb that inhales 4 s / holds 4 s / exhales 6 s (scale + glow), label
  "tarik napas… / tahan… / hembuskan…" under it (small), dim gradient bg.
- **rain**: dark blue night, angled rain streaks with 2 depths + blurred bokeh lights.
- **waves**: 3–4 layered sine-wave filled paths at bottom with gradient, moving at different speeds.
- **minimal**: pure black (OLED), only the HUD at low brightness.

HUD (drawn, not widgets, except bottom controls):
- Big clock `MM:SS` (font ~ 18% of screen height, weight light/200, letter spacing) with a thin
  progress ring around/under it; **drifts slowly** (±3% of screen over minutes) to feel like a
  screensaver and avoid burn-in.
- Task text above clock ("Lagi fokus: <task>"), small kicker.
- Quote line below, rotates every 45 s with cross-fade (≥ 15 short Indonesian
  ADHD-friendly lines, e.g. "Satu langkah kecil dulu.", "Gak harus sempurna, yang penting jalan.").
- Paused state: everything dims, big "Dijeda" + "Spasi untuk lanjut".
- Bottom control bar (real QPushButtons, translucent pill bar): Jeda/Lanjut, Ganti suasana
  (cycles scene), Menyerah (danger). Bar + cursor **auto-hide after 3 s** of no mouse
  movement; any mouse move shows them (fade).
- Keys: Space = pause toggle, S / → = next scene, Esc = give up prompt, F = toggle quotes.
- Give up: in-scene confirm card ("Yakin berhenti? -N poin", Lanjut Fokus / Berhenti) — NOT a
  QMessageBox. Confirm → emit `give_up_confirmed`.
- Alt+F4 / closeEvent while locked: ignore event, show the give-up card instead.
- Deactivation: on `WindowDeactivate` / `ApplicationStateChange` to inactive, if locked and
  grace elapsed and not already handling → emit `left_focus` once per 3 s max, then
  `QTimer.singleShot(150, raise+activateWindow)`.
- Last 10 s: clock gently pulses. Last 60 s: kicker "Hampir selesai!".

## D. `ui_overview.py`
Same two classes (`PINDialog(data, parent)`, `OverviewDialog(data, parent)`), restyled with
object names from theme (Cards, H1/H2/Muted, Primary/Ghost/Danger buttons), frameless-feel
not required. Changes:
- PINDialog: centered card, big PIN field (letter spacing, max 8 chars), Enter submits,
  wrong PIN → shake animation + red helper text (no QMessageBox). 
- Overview tabs: **Pengaturan** (focus default, multipliers, penalty, default scene combo
  from `focus_screen.SCENES` — import lazily, fall back to ids list if import fails —,
  show quotes checkbox, change PIN field with confirm), **Tugas & Reward** (tasks are dicts
  `{"text","done"}`: list shows ✓ for done; delete task, clear done tasks; rewards: list,
  add (name + cost spin inline form, not QInputDialog), delete, edit cost), **Riwayat**
  (history newest first in a read-only QPlainTextEdit, plus a points adjust spin + button
  "Ubah poin" that logs to history), bottom: Simpan (Primary), Reset data (Danger, uses
  `fresh_default()`), Keluar Aplikasi (Ghost).
- Must not break if data is v1 shape (call nothing that assumes keys exist without `.get`).

## E. `ui_timer.py` (MainWindow) + `main.py`
Layout (min 1100×700, default 1280×800):
```
┌ header: "fokus." wordmark · greeting ("Selamat pagi/siang/sore/malam") ── PointsBadge · 🔥streak · theme btn · admin btn
├───────────────┬──────────────────────────────┬──────────────────┤
│ Tugas (Card)  │  Timer (Card, hero)          │ Hadiah (Card)    │
│ input + add   │  ProgressRing (shows chosen  │ reward rows:     │
│ list w/ check │   duration "25:00")          │  name · cost     │
│ done count    │  duration chips 10 15 25 45  │  QProgressBar to │
│ selected task │   60 90 + −/+ stepper (5–180)│  affordability   │
│ highlighted   │  scene picker chips/combo    │  Tukar button    │
│               │  big Primary "Mulai Fokus"   │                  │
│               │  hint: "pilih tugas dulu"    │ Aktivitas terbaru│
│               │  StatTiles: hari ini · sesi ·│ (last 6 history) │
│               │   streak; WeekBars           │                  │
└───────────────┴──────────────────────────────┴──────────────────┘
```
Behaviour:
- Tasks: add (Enter), checkbox toggles done (done tasks struck-through & dimmed, sorted to
  bottom), double-click to start focusing on it, right-click menu: Mulai fokus / Tandai
  selesai / Hapus (user may delete own tasks). Empty state text when no tasks.
- Start: requires selected, not-done task (else Toast warning). Locks duration
  (`_locked_minutes`), logs history, creates `FocusScreen`, connects signals, `start()`,
  1 s QTimer ticking `remaining`, sends `update_time`. Main window stays behind (not hidden).
- Finish: points = minutes × focus_multiplier, `record_session`, history, PointsBadge animates,
  `screen.celebrate(points)`; on `finished_closing` → Toast success, refresh, offer to mark task
  done via ConfirmOverlay ("Tugasnya udah selesai?").
- `left_focus` → penalty (`penalty_points`), history "Keluar fokus! (-N pts)", save,
  `screen.flash_penalty(N)`. Guard: at most once per 3 s.
- `give_up_confirmed` → penalty + history "Menyerah ... (-N pts)", stop timer, `shutdown()`,
  Toast warning.
- `paused_toggled` → stop/start tick timer.
- MainWindow `closeEvent` while a session runs → ignore (focus screen is on top anyway).
- Redeem: ConfirmOverlay, insufficient points → Toast; success → Toast + badge animate.
- Theme toggle: `theme.apply_theme`, persist `dark_mode`, `update()` custom widgets.
- Admin button → PINDialog → OverviewDialog → `normalize` + refresh.
- `main.py`: set `AA_EnableHighDpiScaling` + `AA_UseHighDpiPixmaps` **before** QApplication,
  app name/organization, app font (FONT_STACK first available), window icon drawn with
  QPainter (gradient rounded square + ring), `apply_theme`, show MainWindow.
- Delete `themes.py` and `hardlock.py` (superseded). `main.spec` unchanged except name
  `'Fokus'`. Write `README.md` (Indonesian: features, run, build, data location, shortcuts)
  and update `CHANGES.md` (v2 section on top).

## Quality bar
- No crash paths: every slot defensive; `python -c "import main"` clean; offscreen smoke test
  `QT_QPA_PLATFORM=offscreen` constructing MainWindow + FocusScreen(each scene) and painting
  a few frames must pass.
- No blocking `QMessageBox` during a focus session.
- Comments sparse, Indonesian or English, explain *why* only.
