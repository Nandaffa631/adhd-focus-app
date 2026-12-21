# -*- mode: python ; coding: utf-8 -*-
import sys

# fokus_data.json gak perlu di-bundle: app bikin file default-nya sendiri di
# folder config user (lihat data_manager.py).

# Modul Qt yang gak dipakai app ini, dibuang biar ukuran kecil.
EXCLUDE_QT = [
    'PyQt5.QtWebEngine', 'PyQt5.QtWebEngineCore', 'PyQt5.QtWebEngineWidgets',
    'PyQt5.QtWebChannel', 'PyQt5.QtWebSockets', 'PyQt5.QtWebKit',
    'PyQt5.QtWebKitWidgets', 'PyQt5.QtMultimedia', 'PyQt5.QtMultimediaWidgets',
    'PyQt5.QtSql', 'PyQt5.QtNetwork', 'PyQt5.QtQml', 'PyQt5.QtQuick',
    'PyQt5.QtQuickWidgets', 'PyQt5.QtSvg', 'PyQt5.QtXml', 'PyQt5.QtXmlPatterns',
    'PyQt5.QtTest', 'PyQt5.QtBluetooth', 'PyQt5.QtNfc', 'PyQt5.QtSensors',
    'PyQt5.QtSerialPort', 'PyQt5.QtPositioning', 'PyQt5.QtLocation',
    'PyQt5.QtDesigner', 'PyQt5.QtHelp', 'PyQt5.QtOpenGL', 'PyQt5.QtPrintSupport',
    'PyQt5.QtDBus', 'PyQt5.Qt3DCore', 'PyQt5.QtRemoteObjects',
]

EXCLUDES = EXCLUDE_QT + [
    'tkinter', '_tkinter', 'unittest', 'pydoc', 'doctest', 'test',
    'numpy.tests', 'numpy.testing', 'numpy.f2py', 'numpy.distutils',
    'numpy._pyinstaller.tests', 'distutils', 'setuptools', 'pip',
]

icon = 'assets/icon.ico' if sys.platform.startswith('win') else None

a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=[],
    datas=[],
    hiddenimports=['numpy'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=EXCLUDES,
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='Fokus',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,  # UPX sering memicu false positive antivirus
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=icon,
)
