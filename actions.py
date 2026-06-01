"""Ejecutor de acciones devueltas por el LLM / agente."""

import os
import re as _re
import subprocess
import time
import urllib.parse
import webbrowser
from pathlib import Path

import pyautogui

import apps

pyautogui.FAILSAFE = False


def _press_n(key, n=1):
    for _ in range(n):
        pyautogui.press(key)


def _resolve_path(path):
    key = (path or "").strip().lower()
    home = Path.home()
    table = {
        "desktop": home / "Desktop", "escritorio": home / "Desktop",
        "documents": home / "Documents", "documentos": home / "Documents",
        "downloads": home / "Downloads", "descargas": home / "Downloads",
        "music": home / "Music", "musica": home / "Music",
        "pictures": home / "Pictures", "imagenes": home / "Pictures",
        "videos": home / "Videos",
    }
    if key in table:
        return table[key]
    return Path(path).expanduser()


def _open_any_url(url):
    has_scheme = bool(_re.match(r"^[a-zA-Z][a-zA-Z0-9+.\-]*:", url))
    if not has_scheme:
        url = "https://" + url
    if url.startswith(("http://", "https://")):
        webbrowser.open(url)
    else:
        subprocess.Popen(f'start "" "{url}"', shell=True)
    return url


def _volume(action, value=None):
    action = (action or "").lower()
    if action == "up":
        _press_n("volumeup", 5)
        return True, "Subiendo volumen"
    if action == "down":
        _press_n("volumedown", 5)
        return True, "Bajando volumen"
    if action == "mute":
        pyautogui.press("volumemute")
        return True, "Silenciado"
    return False, f"Volumen desconocido: {action}"


def _media(action):
    key_map = {
        "play_pause": "playpause", "play": "playpause", "pause": "playpause",
        "next": "nexttrack", "previous": "prevtrack", "prev": "prevtrack",
        "stop": "stop",
    }
    k = key_map.get((action or "").lower())
    if not k:
        return False, f"Medios desconocido: {action}"
    pyautogui.press(k)
    return True, f"Medios: {action}"


def _open_steam_game(name):
    """Busca el juego en la biblioteca local de Steam y lo lanza por su APPID."""
    try:
        import steam_registry
    except ImportError:
        return False, "Modulo steam_registry no disponible."
    appid, real_name = steam_registry.find_appid(name)
    if appid:
        url = f"steam://rungameid/{appid}"
        subprocess.Popen(f'start "" "{url}"', shell=True)
        return True, f"Abriendo {real_name} (appid {appid})"
    # Fallback: abre Steam y deja que el usuario busque.
    subprocess.Popen('start "" "steam://"', shell=True)
    return False, (
        f"No encontre '{name}' en tu biblioteca de Steam. Abri Steam para que lo busques."
    )


def _play_youtube_first(query):
    try:
        import yt_dlp
    except ImportError:
        webbrowser.open(
            "https://www.youtube.com/results?search_query=" + urllib.parse.quote(query)
        )
        return True, f"yt-dlp no instalado, abriendo busqueda: {query}"

    opts = {
        "quiet": True, "no_warnings": True, "skip_download": True,
        "extract_flat": True, "default_search": "ytsearch1:",
        "noplaylist": True,
    }
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(f"ytsearch1:{query}", download=False)
    except Exception as e:
        webbrowser.open(
            "https://www.youtube.com/results?search_query=" + urllib.parse.quote(query)
        )
        return False, f"yt-dlp fallo ({e}), abri resultados"

    entries = (info or {}).get("entries") or []
    if not entries:
        webbrowser.open(
            "https://www.youtube.com/results?search_query=" + urllib.parse.quote(query)
        )
        return False, f"Sin resultados para: {query}"

    first = entries[0]
    vid = first.get("id") or first.get("url")
    title = first.get("title", "")
    url = f"https://www.youtube.com/watch?v={vid}"
    webbrowser.open(url)
    return True, f"Reproduciendo: {title}"


def _screenshot():
    folder = Path.home() / "Pictures" / "Jarvis"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"screenshot_{int(time.time())}.png"
    img = pyautogui.screenshot()
    img.save(str(path))
    return True, str(path)


def _shutdown(action, delay=30):
    action = (action or "shutdown").lower()
    delay = int(delay or 30)
    if action == "shutdown":
        subprocess.Popen(f"shutdown /s /t {delay}", shell=True)
        return True, f"Apagando en {delay}s (cancelar: shutdown /a)"
    if action == "restart":
        subprocess.Popen(f"shutdown /r /t {delay}", shell=True)
        return True, f"Reiniciando en {delay}s"
    if action == "sleep":
        subprocess.Popen("rundll32.exe powrprof.dll,SetSuspendState 0,1,0", shell=True)
        return True, "Suspendiendo"
    if action == "logout":
        subprocess.Popen("shutdown /l", shell=True)
        return True, "Cerrando sesion"
    if action == "cancel":
        subprocess.Popen("shutdown /a", shell=True)
        return True, "Apagado cancelado"
    return False, f"Apagado desconocido: {action}"


def _wait(seconds):
    try:
        s = float(seconds)
    except (TypeError, ValueError):
        return False, "seconds invalido"
    s = max(0.0, min(s, 10.0))
    time.sleep(s)
    return True, f"Espere {s}s"


def _read_clipboard():
    try:
        import tkinter
        root = tkinter.Tk()
        root.withdraw()
        text = root.clipboard_get()
        root.update()
        root.destroy()
        return True, text[:3000]
    except Exception as e:
        return False, f"No pude leer portapapeles: {e}"


def _write_clipboard(text):
    try:
        import tkinter
        root = tkinter.Tk()
        root.withdraw()
        root.clipboard_clear()
        root.clipboard_append(text or "")
        root.update()
        root.destroy()
        return True, f"Copiado ({len(text or '')} chars)"
    except Exception as e:
        return False, f"No pude escribir portapapeles: {e}"


def _list_files(path):
    target = _resolve_path(path)
    if not target.exists():
        return False, f"No existe: {target}"
    if not target.is_dir():
        return False, f"No es carpeta: {target}"
    items = []
    for p in sorted(target.iterdir()):
        kind = "[DIR]" if p.is_dir() else "[FILE]"
        items.append(f"{kind} {p.name}")
        if len(items) >= 80:
            items.append("... (truncado)")
            break
    return True, "\n".join(items) if items else "(vacia)"


def _read_file(path):
    target = _resolve_path(path)
    if not target.exists():
        return False, f"No existe: {target}"
    if not target.is_file():
        return False, f"No es archivo: {target}"
    try:
        with open(target, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read(3000)
        return True, content
    except Exception as e:
        return False, f"Error leyendo: {e}"


def _write_file(path, text):
    target = _resolve_path(path)
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        with open(target, "w", encoding="utf-8") as f:
            f.write(text or "")
        return True, f"Escrito: {target}"
    except Exception as e:
        return False, f"Error escribiendo: {e}"


ASK_USER_HANDLER = None


def _ask_user(question):
    if ASK_USER_HANDLER is None:
        print(f"\n[Jarvis pregunta]: {question}")
        try:
            answer = input("> ").strip()
        except (EOFError, KeyboardInterrupt):
            answer = ""
        return True, answer
    answer = ASK_USER_HANDLER(question) or ""
    return True, answer


def execute(action, params):
    params = params or {}
    action = (action or "").lower()
    try:
        if action == "open_app":
            return apps.open_app(params.get("name", ""))

        if action == "open_url":
            url = params.get("url", "").strip()
            if not url:
                return False, "URL vacia."
            final = _open_any_url(url)
            return True, f"Abriendo {final}"

        if action == "search_web":
            q = params.get("query", "").strip()
            if not q:
                return False, "Busqueda vacia."
            webbrowser.open("https://www.google.com/search?q=" + urllib.parse.quote(q))
            return True, f"Buscando: {q}"

        if action == "search_youtube":
            q = params.get("query", "").strip()
            if not q:
                return False, "Busqueda vacia."
            webbrowser.open(
                "https://www.youtube.com/results?search_query=" + urllib.parse.quote(q)
            )
            return True, f"YouTube: {q}"

        if action == "play_youtube":
            q = params.get("query", "").strip()
            if not q:
                return False, "Busqueda vacia."
            return _play_youtube_first(q)

        if action == "open_steam_game":
            return _open_steam_game(params.get("name", ""))

        if action == "open_folder":
            return apps.open_folder(params.get("path", ""))

        if action == "volume":
            return _volume(params.get("action", ""), params.get("value"))

        if action == "media":
            return _media(params.get("action", "play_pause"))

        if action == "screenshot":
            return _screenshot()

        if action == "lock":
            subprocess.Popen("rundll32.exe user32.dll,LockWorkStation", shell=True)
            return True, "Bloqueando equipo"

        if action == "shutdown":
            return _shutdown(params.get("action", "shutdown"), params.get("delay", 30))

        if action == "type_text":
            text = params.get("text", "")
            if not text:
                return False, "Texto vacio."
            pyautogui.typewrite(text, interval=0.02)
            return True, "Texto escrito"

        if action == "hotkey":
            keys = params.get("keys", [])
            if not isinstance(keys, list) or not keys:
                return False, "Atajo vacio."
            pyautogui.hotkey(*[str(k).lower() for k in keys])
            return True, f"Atajo: {'+'.join(keys)}"

        if action == "shell":
            cmd = params.get("command", "")
            if not cmd:
                return False, "Comando vacio."
            subprocess.Popen(cmd, shell=True)
            return True, "Comando ejecutado"

        if action == "wait":
            return _wait(params.get("seconds", 1))

        if action == "read_clipboard":
            return _read_clipboard()

        if action == "write_clipboard":
            return _write_clipboard(params.get("text", ""))

        if action == "list_files":
            return _list_files(params.get("path", ""))

        if action == "read_file":
            return _read_file(params.get("path", ""))

        if action == "write_file":
            return _write_file(params.get("path", ""), params.get("text", ""))

        if action == "ask_user":
            return _ask_user(params.get("question", "Puedes aclarar?"))

        if action in ("finish", "respond", "done"):
            return True, ""

        return False, f"Accion desconocida: {action}"

    except Exception as e:
        return False, f"Error ejecutando '{action}': {e}"
