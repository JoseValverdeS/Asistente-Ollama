# -*- mode: python ; coding: utf-8 -*-
"""Spec de PyInstaller para empaquetar Jarvis como Jarvis.exe.

Genera dist/Jarvis/Jarvis.exe (modo --onedir, arranque rápido).
Para regenerar: build.bat   (o: pyinstaller Jarvis.spec --clean --noconfirm)

Notas:
  - Bundlea explicitamente los assets de faster-whisper (silero_vad_v6.onnx)
    porque PyInstaller no los copia por defecto. Sin esto, el VAD falla con
    "NO_SUCHFILE: silero_vad_v6.onnx".
  - Tambien recolecta customtkinter (temas .json) y pyautogui (datos varios).
"""

from PyInstaller.utils.hooks import collect_data_files, collect_submodules

block_cipher = None


# ============================================================
# Datos de librerias que tienen archivos no-.py
# ============================================================
datas = [
    ('config.py', '.'),
]

# faster-whisper: incluye assets/silero_vad_v6.onnx (CRITICO para VAD)
datas += collect_data_files('faster_whisper')

# customtkinter: incluye assets/ (temas, fuentes, iconos)
datas += collect_data_files('customtkinter')

# pyautogui: archivos varios
try:
    datas += collect_data_files('pyautogui')
except Exception:
    pass

# pynput: a veces tiene datos
try:
    datas += collect_data_files('pynput')
except Exception:
    pass

# Sounddevice DLL de PortAudio: ya viene como binary, no como data
# pero por si acaso forzamos su deteccion
try:
    datas += collect_data_files('sounddevice')
except Exception:
    pass


# ============================================================
# Hidden imports (modulos que PyInstaller no detecta automaticamente)
# ============================================================
hiddenimports = [
    'customtkinter',
    'edge_tts',
    'sounddevice',
    'pyautogui',
    'pynput',
    'pynput.keyboard._win32',
    'pynput.mouse._win32',
    'yt_dlp',
    'faster_whisper',
    'ollama',
    'tkinter',
    'onnxruntime',  # usado por faster-whisper para el VAD
    # Nuestros propios modulos
    'config', 'audio_io', 'stt', 'tts', 'llm', 'actions', 'apps',
    'agent', 'steam_registry',
]

# Recolecta submodulos de faster_whisper (a veces hay imports dinamicos)
try:
    hiddenimports += collect_submodules('faster_whisper')
except Exception:
    pass

try:
    hiddenimports += collect_submodules('customtkinter')
except Exception:
    pass


a = Analysis(
    ['gui.py'],
    pathex=[],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['matplotlib', 'PyQt5', 'PyQt6', 'PySide2', 'PySide6'],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='Jarvis',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=None,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name='Jarvis',
)
