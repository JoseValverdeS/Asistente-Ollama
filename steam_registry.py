"""Detección automática de juegos de Steam instalados.

Steam guarda en C:\\Program Files (x86)\\Steam\\steamapps\\libraryfolders.vdf
las rutas de todas las bibliotecas. Por cada biblioteca, los juegos instalados
tienen un archivo appmanifest_<APPID>.acf con su nombre y APPID.

Este modulo parsea esos archivos y construye un dict nombre->APPID.
"""

from __future__ import annotations

import re
import unicodedata
from pathlib import Path


def _strip_accents(s):
    s = unicodedata.normalize("NFD", s)
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def _norm(s):
    """Minusculas, sin acentos, sin puntuacion para comparar."""
    s = _strip_accents((s or "").lower())
    s = re.sub(r"[^a-z0-9]+", " ", s).strip()
    return s


def _find_steam_root():
    """Busca la carpeta raiz de Steam (Windows)."""
    # 1) Registro de Windows
    try:
        import winreg
        for hive, path in [
            (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Valve\Steam"),
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Valve\Steam"),
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Valve\Steam"),
        ]:
            try:
                key = winreg.OpenKey(hive, path)
                value = None
                for name in ("SteamPath", "InstallPath"):
                    try:
                        value, _ = winreg.QueryValueEx(key, name)
                        break
                    except OSError:
                        continue
                winreg.CloseKey(key)
                if value:
                    p = Path(value)
                    if p.exists():
                        return p
            except OSError:
                continue
    except ImportError:
        pass

    # 2) Rutas comunes
    for p in [
        r"C:\Program Files (x86)\Steam",
        r"C:\Program Files\Steam",
        r"D:\Steam",
        r"D:\Program Files (x86)\Steam",
        r"E:\Steam",
    ]:
        if Path(p).exists():
            return Path(p)
    return None


def _parse_libraryfolders(vdf_text):
    """Devuelve la lista de rutas que aparecen como 'path' en libraryfolders.vdf."""
    return re.findall(r'"path"\s*"([^"]+)"', vdf_text, flags=re.IGNORECASE)


def _parse_acf(text):
    appid_m = re.search(r'"appid"\s*"(\d+)"', text)
    name_m = re.search(r'"name"\s*"([^"]+)"', text)
    if appid_m and name_m:
        return appid_m.group(1), name_m.group(1)
    return None, None


_cache = None


def list_installed_games(refresh=False):
    """Devuelve dict {nombre_original: appid} de los juegos Steam instalados."""
    global _cache
    if _cache is not None and not refresh:
        return _cache

    games = {}
    root = _find_steam_root()
    if not root:
        _cache = {}
        return _cache

    libraries = [root / "steamapps"]
    vdf = root / "steamapps" / "libraryfolders.vdf"
    if vdf.exists():
        try:
            text = vdf.read_text(encoding="utf-8", errors="ignore")
            for path in _parse_libraryfolders(text):
                # Las rutas en VDF a veces tienen barras dobles escapadas.
                path = path.replace("\\\\", "\\")
                lib = Path(path) / "steamapps"
                if lib.exists() and lib not in libraries:
                    libraries.append(lib)
        except OSError:
            pass

    for lib in libraries:
        if not lib.exists():
            continue
        try:
            for acf in lib.glob("appmanifest_*.acf"):
                try:
                    text = acf.read_text(encoding="utf-8", errors="ignore")
                    appid, name = _parse_acf(text)
                    if appid and name:
                        games[name] = appid
                except OSError:
                    continue
        except OSError:
            continue

    _cache = games
    return games


def find_appid(name):
    """Busca un APPID por nombre. Devuelve (appid, nombre_real) o (None, None).

    Estrategia:
      1) match exacto normalizado
      2) match substring (en ambos sentidos)
      3) match por overlap de palabras (>=1 palabra clave en comun)
    """
    if not name:
        return None, None
    games = list_installed_games()
    if not games:
        return None, None

    target = _norm(name)
    norm_map = {_norm(k): (v, k) for k, v in games.items()}

    # 1) Exacto
    if target in norm_map:
        appid, real = norm_map[target]
        return appid, real

    # 2) Substring
    for k, (appid, real) in norm_map.items():
        if target and (target in k or k in target):
            return appid, real

    # 3) Overlap por palabras (al menos 1 palabra clave)
    target_words = set(target.split())
    if not target_words:
        return None, None
    best = (None, None, 0)
    for k, (appid, real) in norm_map.items():
        kw = set(k.split())
        overlap = len(target_words & kw)
        if overlap > best[2]:
            best = (appid, real, overlap)
    if best[2] >= 1:
        return best[0], best[1]
    return None, None
