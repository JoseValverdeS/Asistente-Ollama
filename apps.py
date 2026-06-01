"""Registro de aplicaciones y carpetas conocidas de Windows."""

import os
import shutil
import subprocess
import unicodedata
from pathlib import Path

USER_HOME = Path.home()

# Nombre normalizado -> comando que Windows entiende
APP_REGISTRY: dict[str, str] = {
    # Navegadores
    "chrome": "start chrome",
    "google chrome": "start chrome",
    "firefox": "start firefox",
    "edge": "start msedge",
    "microsoft edge": "start msedge",
    "navegador": "start chrome",
    "brave": "start brave",
    "opera": "start opera",

    # Office
    "word": "start winword",
    "microsoft word": "start winword",
    "excel": "start excel",
    "microsoft excel": "start excel",
    "powerpoint": "start powerpnt",
    "microsoft powerpoint": "start powerpnt",
    "outlook": "start outlook",
    "onenote": "start onenote",

    # Utilidades Windows
    "notepad": "start notepad",
    "bloc de notas": "start notepad",
    "block de notas": "start notepad",
    "calc": "start calc",
    "calculadora": "start calc",
    "paint": "start mspaint",
    "pintura": "start mspaint",
    "explorer": "explorer",
    "explorador": "explorer",
    "explorador de archivos": "explorer",
    "cmd": "start cmd",
    "consola": "start cmd",
    "powershell": "start powershell",
    "terminal": "start wt",
    "windows terminal": "start wt",
    "settings": "start ms-settings:",
    "configuracion": "start ms-settings:",
    "configuraciones": "start ms-settings:",
    "ajustes": "start ms-settings:",
    "taskmanager": "start taskmgr",
    "administrador de tareas": "start taskmgr",
    "registro": "start regedit",
    "editor de registro": "start regedit",

    # Apps populares
    "spotify": "start spotify:",
    "discord": "start discord:",
    "vscode": "code",
    "visual studio code": "code",
    "code": "code",
    "steam": "start steam:",
    "epic games": "start com.epicgames.launcher:",
    "telegram": "start telegram:",
    "whatsapp": "start whatsapp:",
    "obs": "start obs",
    "obs studio": "start obs",
    "vlc": "start vlc",
    "zoom": "start zoommtg:",
    "teams": "start msteams:",
    "microsoft teams": "start msteams:",
    "slack": "start slack:",
    "ollama": "start ollama",
    "github desktop": "start github",
}

KNOWN_FOLDERS: dict[str, Path] = {
    "desktop": USER_HOME / "Desktop",
    "escritorio": USER_HOME / "Desktop",
    "documents": USER_HOME / "Documents",
    "documentos": USER_HOME / "Documents",
    "downloads": USER_HOME / "Downloads",
    "descargas": USER_HOME / "Downloads",
    "music": USER_HOME / "Music",
    "musica": USER_HOME / "Music",
    "pictures": USER_HOME / "Pictures",
    "imagenes": USER_HOME / "Pictures",
    "videos": USER_HOME / "Videos",
    "video": USER_HOME / "Videos",
}


def _normalize(s: str) -> str:
    """Minúsculas, sin acentos y sin espacios extras."""
    s = s.strip().lower()
    s = unicodedata.normalize("NFD", s)
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return s


# Versión normalizada del registro (para que coincida sin importar acentos).
_APP_NORM = {_normalize(k): v for k, v in APP_REGISTRY.items()}
_FOLDER_NORM = {_normalize(k): v for k, v in KNOWN_FOLDERS.items()}


def open_app(name: str) -> tuple[bool, str]:
    if not name:
        return False, "Nombre de aplicación vacío."

    key = _normalize(name)

    # 1) Match exacto en el registro
    if key in _APP_NORM:
        cmd = _APP_NORM[key]
        subprocess.Popen(cmd, shell=True)
        return True, f"Abriendo {name}"

    # 2) Match por substring (ej. "abre el chrome de google")
    for k, cmd in _APP_NORM.items():
        if k in key or key in k:
            subprocess.Popen(cmd, shell=True)
            return True, f"Abriendo {k}"

    # 3) ¿Está en el PATH como ejecutable?
    exe = shutil.which(name) or shutil.which(key)
    if exe:
        subprocess.Popen([exe])
        return True, f"Abriendo {name}"

    # 4) Último recurso: dejarle a Windows que adivine vía "start"
    try:
        subprocess.Popen(f'start "" "{name}"', shell=True)
        return True, f"Intentando abrir {name}"
    except Exception as e:
        return False, f"No pude abrir {name}: {e}"


def open_folder(path_or_key: str) -> tuple[bool, str]:
    if not path_or_key:
        return False, "Carpeta no especificada."

    key = _normalize(path_or_key)
    target: Path | None = None

    if key in _FOLDER_NORM:
        target = _FOLDER_NORM[key]
    else:
        p = Path(path_or_key)
        if p.exists():
            target = p

    if target and target.exists():
        os.startfile(str(target))
        return True, f"Abriendo {target}"
    return False, f"No encontré la carpeta: {path_or_key}"
