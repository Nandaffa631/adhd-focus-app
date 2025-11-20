# themes.py - simple QSS themes (light/dark safe for eyes)
LIGHT_QSS = """
QWidget { background-color: #dfe3e6; color: #2f2f2f; font-family: 'Segoe UI', Arial; font-size:13px; }
QFrame#Card { background-color: #ffffff; border-radius:8px; border:1px solid #c7ccd1; padding:8px; }
QPushButton { background:#e6eaed; border:1px solid #c7ccd1; border-radius:6px; padding:6px; }
QLineEdit, QTextEdit, QListWidget, QSpinBox, QComboBox { background:#f7f9fa; border:1px solid #c7ccd1; border-radius:6px; padding:6px; }
"""
DARK_QSS = """
QWidget { background-color: #2b2d31; color: #f0f0f0; font-family: 'Segoe UI', Arial; font-size:13px; }
QFrame#Card { background-color: #313338; border-radius:8px; border:1px solid #3e4147; padding:8px; }
QPushButton { background:#3c3f44; border:1px solid #3e4147; border-radius:6px; padding:6px; color:#f1f1f1; }
QLineEdit, QTextEdit, QListWidget, QSpinBox, QComboBox { background:#3a3d41; border:1px solid #4b4e54; border-radius:6px; padding:6px; color:#f1f1f1; }
"""
