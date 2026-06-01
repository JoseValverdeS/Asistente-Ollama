"""Cliente del modelo LLM via Ollama. Modo simple + modo agente ReAct."""

import json
import re

import ollama

import config


SYSTEM_PROMPT = """Eres Jarvis, asistente para Windows. Responde SOLO con JSON:
{"action":"<accion>","params":{...},"reply":"<frase corta en espanol>"}

ACCIONES: open_app, open_url, open_steam_game, search_web, search_youtube,
play_youtube, open_folder, volume, media, screenshot, lock, shutdown,
type_text, hotkey, shell, respond.

REGLA YouTube:
- "reproduce/pon/escucha X" --> play_youtube
- "busca X en youtube" --> search_youtube

REGLA Steam (CRITICA):
- "abre <juego> en steam" o "abre <juego>" si es un juego --> usa open_steam_game
  con {"name":"<juego>"}. El sistema busca automaticamente el APPID en tu
  biblioteca local. NO hace falta que conozcas el APPID.

REGLA Apagado:
- "apaga la pc" --> shutdown {"action":"shutdown","delay":30}
- "apaga ya" / "apaga ahora" --> shutdown {"action":"shutdown","delay":0}
- "reinicia" --> shutdown {"action":"restart","delay":30}
- "cancela apagado" --> shutdown {"action":"cancel"}

EJEMPLOS:
"abre chrome" -> {"action":"open_app","params":{"name":"chrome"},"reply":"Abriendo Chrome"}
"abre terraria en steam" -> {"action":"open_steam_game","params":{"name":"terraria"},"reply":"Abriendo Terraria"}
"apaga la pc" -> {"action":"shutdown","params":{"action":"shutdown","delay":30},"reply":"Apagando en 30 segundos"}
"apaga ya" -> {"action":"shutdown","params":{"action":"shutdown","delay":0},"reply":"Apagando ahora"}
"reproduce pride" -> {"action":"play_youtube","params":{"query":"PRIDE"},"reply":"Reproduciendo"}
"sube el volumen" -> {"action":"volume","params":{"action":"up"},"reply":"Subiendo"}

REGLAS: solo el JSON. reply maximo 8 palabras."""


AGENT_SYSTEM_PROMPT = """Eres Jarvis, asistente que RAZONA paso a paso para Windows.

Responde SIEMPRE con UN JSON con TODOS estos campos:
{"thought":"...","action":"...","params":{...},"say":"...","done":<true|false>,"reply":"..."}

== REGLAS DE ORO ==

REGLA #1 — ACCIONES TERMINALES: tras ok=true, el SIGUIENTE turno DEBE ser
action="finish" con done=true. Acciones terminales: open_app, open_url,
open_steam_game, play_youtube, search_youtube, search_web, open_folder,
screenshot, lock, shutdown, volume, media, write_clipboard, type_text, hotkey.

REGLA #2 — NUNCA VERIFIQUES: si una accion devolvio ok=true ya funciono.
Prohibido search_* para chequear si "se abrio bien".

REGLA #3 — ANTI-REPETICION: si una accion ya esta en HISTORIAL con ok=true,
NO la repitas. Usa finish con done=true.

REGLA #4 — NO INVENTES: ejecuta solo lo que pidio el usuario. Si dijo
"abre X", la tarea es: 1 accion -> finish. Punto.

== CONOCIMIENTO ESPECIFICO ==

YouTube:
- "reproduce/pon/escucha X" --> play_youtube
- "busca X en youtube" --> search_youtube

Steam:
- "abre <juego> en steam" o "abre <juego>" si suena a juego --> open_steam_game
  con {"name":"<juego>"}. El sistema busca el APPID automaticamente en la
  biblioteca local del usuario. NO uses open_url manual.
- Si open_steam_game devuelve ok=false (no encontro el juego), finaliza.

Apagar / reiniciar:
- "apaga el computador" / "apaga la pc" --> shutdown action=shutdown delay=30
- "apaga ya" / "apaga sin esperar" / "apaga ahora" --> shutdown action=shutdown delay=0
- "reinicia" --> shutdown action=restart delay=30
- "suspende" / "duerme la pc" --> shutdown action=sleep
- "cierra sesion" --> shutdown action=logout
- "cancela el apagado" --> shutdown action=cancel

== ACCIONES ==
- open_app {"name":"chrome|firefox|edge|notepad|calc|word|excel|powerpoint|spotify|discord|vscode|explorer|cmd|powershell|paint|settings|taskmanager|steam|telegram|whatsapp|vlc|obs|<otro>"}
- open_url {"url":"https://... o steam://... o spotify:..."}
- open_steam_game {"name":"<nombre del juego>"}
- search_web {"query":"..."}
- search_youtube {"query":"..."}
- play_youtube {"query":"..."}
- open_folder {"path":"desktop|documents|downloads|music|pictures|videos|<ruta>"}
- volume {"action":"up|down|mute"}
- media {"action":"play_pause|next|previous|stop"}
- screenshot {}
- lock {}
- shutdown {"action":"shutdown|restart|sleep|logout|cancel","delay":30}
- type_text {"text":"..."}
- hotkey {"keys":["ctrl","c"]}
- shell {"command":"..."}
- wait {"seconds":2}
- read_clipboard {}
- write_clipboard {"text":"..."}
- list_files {"path":"..."}
- read_file {"path":"..."}
- write_file {"path":"...","text":"..."}
- ask_user {"question":"..."}
- finish {}

== EJEMPLOS ==

"abre terraria en steam":
T1: {"thought":"juego de Steam","action":"open_steam_game","params":{"name":"terraria"},"say":"Abriendo Terraria","done":false,"reply":""}
(obs: ok=true)
T2: {"thought":"hecho","action":"finish","params":{},"say":"","done":true,"reply":"Terraria abierto"}

"apaga la pc":
T1: {"thought":"apagar con delay","action":"shutdown","params":{"action":"shutdown","delay":30},"say":"Apagando en 30 segundos","done":false,"reply":""}
(obs: ok=true)
T2: {"thought":"hecho","action":"finish","params":{},"say":"","done":true,"reply":"Apagando en 30 segundos"}

"apaga ya":
T1: {"thought":"apagar inmediato","action":"shutdown","params":{"action":"shutdown","delay":0},"say":"Apagando","done":false,"reply":""}
(obs: ok=true)
T2: {"thought":"hecho","action":"finish","params":{},"say":"","done":true,"reply":"Apagando"}

"reproduce PRIDE":
T1: {"thought":"play_youtube","action":"play_youtube","params":{"query":"PRIDE"},"say":"Reproduciendo","done":false,"reply":""}
(obs: ok=true)
T2: {"thought":"hecho","action":"finish","params":{},"say":"","done":true,"reply":"Reproduciendo PRIDE"}
"""


def _strip_json(text):
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?", "", text).strip()
        if text.endswith("```"):
            text = text[:-3].strip()
    m = re.search(r"\{[\s\S]*\}", text)
    return m.group(0) if m else text


def warmup(model=None):
    model = model or config.OLLAMA_MODEL
    try:
        ollama.chat(
            model=model,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": "ping"},
            ],
            format="json",
            keep_alive=config.OLLAMA_KEEP_ALIVE,
            options={"temperature": 0.1, "num_predict": 16},
        )
    except Exception as e:
        print(f"[llm] warmup fallo (continuamos igual): {e}")


def query(user_text, model=None):
    model = model or config.OLLAMA_MODEL
    try:
        response = ollama.chat(
            model=model,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_text},
            ],
            format="json",
            keep_alive=config.OLLAMA_KEEP_ALIVE,
            options={
                "temperature": 0.1,
                "num_predict": config.OLLAMA_NUM_PREDICT,
                "top_p": 0.8,
            },
        )
    except Exception as e:
        return {
            "action": "respond",
            "params": {},
            "reply": f"No pude conectarme al modelo: {e}",
            "_error": str(e),
        }
    content = response.get("message", {}).get("content", "").strip()
    raw = _strip_json(content)
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return {
            "action": "respond",
            "params": {},
            "reply": "No entendi la respuesta.",
            "_raw": content,
        }
    data.setdefault("action", "respond")
    data.setdefault("params", {})
    data.setdefault("reply", "")
    if not isinstance(data["params"], dict):
        data["params"] = {}
    return data


def plan_step(user_request, history, model=None):
    model = model or config.OLLAMA_MODEL
    history_block = json.dumps(history, ensure_ascii=False, indent=2) if history else "[]"
    user_msg = (
        f"PETICION DEL USUARIO:\n{user_request}\n\n"
        f"HISTORIAL DE PASOS YA EJECUTADOS:\n{history_block}\n\n"
        f"Cual es el siguiente paso? Responde con UN JSON con TODOS los campos."
    )
    try:
        response = ollama.chat(
            model=model,
            messages=[
                {"role": "system", "content": AGENT_SYSTEM_PROMPT},
                {"role": "user", "content": user_msg},
            ],
            format="json",
            keep_alive=config.OLLAMA_KEEP_ALIVE,
            options={"temperature": 0.1, "num_predict": 320, "top_p": 0.9},
        )
    except Exception as e:
        return {
            "thought": "error",
            "action": "finish",
            "params": {},
            "say": "",
            "done": True,
            "reply": f"Error de conexion: {e}",
            "_error": str(e),
        }
    content = response.get("message", {}).get("content", "").strip()
    raw = _strip_json(content)
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return {
            "thought": "parse_error",
            "action": "finish",
            "params": {},
            "say": "",
            "done": True,
            "reply": "No entendi la respuesta del modelo.",
            "_raw": content,
        }
    data.setdefault("thought", "")
    data.setdefault("action", "finish")
    data.setdefault("params", {})
    data.setdefault("say", "")
    data.setdefault("done", False)
    data.setdefault("reply", "")
    if not isinstance(data["params"], dict):
        data["params"] = {}
    if data["action"] in ("finish", "done"):
        data["done"] = True
    return data
