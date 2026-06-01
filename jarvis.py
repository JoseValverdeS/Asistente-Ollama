"""Jarvis - asistente de IA local controlado por voz."""

from __future__ import annotations

import argparse
import datetime as _dt
import re
import sys
import threading
import time
import unicodedata

import numpy as np

import config
import audio_io
import stt
import tts
import llm
import actions
import agent


def _strip_accents(s):
    s = unicodedata.normalize("NFD", s)
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


WAKE_WORDS = [_strip_accents(w.lower()) for w in config.WAKE_WORDS]

WAKE_PATTERN = re.compile(
    r"\b(" + "|".join(re.escape(w) for w in WAKE_WORDS) + r")\b",
    re.IGNORECASE,
)


def contains_wake_word(text):
    if not text:
        return False, ""
    norm = _strip_accents(text.lower())
    m = WAKE_PATTERN.search(norm)
    if not m:
        return False, ""
    tail = text[m.end():].strip(" ,.!?¿¡:;\"'")
    return True, tail


def _log(prefix, msg):
    now = _dt.datetime.now().strftime("%H:%M:%S")
    print(f"[{now}] {prefix} {msg}")


def _voice_ask_user(question):
    tts.speak(question)
    _log("ask_user", "esperando respuesta...")
    a = audio_io.record_until_silence(max_seconds=8)
    answer = stt.transcribe(a, model_size=config.COMMAND_MODEL)
    _log("ask_user", f"-> {answer!r}")
    return answer


def _text_ask_user(question):
    print(f"\n[Jarvis pregunta]: {question}")
    try:
        return input("> ").strip()
    except (EOFError, KeyboardInterrupt):
        return ""


def handle_command(command_text):
    if not command_text:
        tts.speak("No te escuche bien, repitelo por favor.")
        return

    t0 = time.time()
    _log("comando", command_text)

    if not config.AGENT_MODE:
        response = llm.query(command_text)
        _log("llm", f"{time.time() - t0:.1f}s")
        action = response.get("action", "respond")
        params = response.get("params", {})
        reply = response.get("reply", "")
        _log("accion", f"{action}  params={params}")
        if reply:
            _log("reply", reply)
            tts.speak_async(reply)
        ok, msg = actions.execute(action, params)
        _log("resultado", f"ok={ok}  {msg}  (total {time.time() - t0:.1f}s)")
        return

    result = agent.run(
        command_text,
        max_steps=config.AGENT_MAX_STEPS,
        on_log=lambda prefix, msg: _log(f"agente-{prefix}", msg),
    )
    if result.reply:
        _log("reply", result.reply)
        tts.speak_async(result.reply)
    _log(
        "fin",
        f"pasos={len(result.steps)} completed={result.completed} "
        f"total={time.time() - t0:.1f}s",
    )


# ============================================================
# Precarga de modelos (usada por todos los loops)
# ============================================================
def _preload_models():
    print("Precargando modelos (puede tardar la primera vez)...")
    def _load_whisper():
        stt.get_model(config.WAKE_MODEL)
        if config.COMMAND_MODEL != config.WAKE_MODEL:
            stt.get_model(config.COMMAND_MODEL)
    def _load_llm():
        llm.warmup()
    t_wh = threading.Thread(target=_load_whisper, daemon=True)
    t_lm = threading.Thread(target=_load_llm, daemon=True)
    t_wh.start(); t_lm.start()
    t_wh.join(); t_lm.join()
    print("Listo.")


def _print_header(mode_label):
    print()
    print("=" * 60)
    print("  JARVIS - asistente de IA local")
    print("=" * 60)
    print(f"Modo       : {mode_label}")
    print(f"Ollama     : {config.OLLAMA_MODEL}  (keep_alive={config.OLLAMA_KEEP_ALIVE})")
    print(f"Whisper    : wake={config.WAKE_MODEL}  cmd={config.COMMAND_MODEL}")
    print(f"Voz TTS    : {config.TTS_VOICE}    ACK={config.ACK_MODE}")
    if config.AGENT_MODE:
        print("Razonamiento: AGENTE (multi-paso)")
    print()


# ============================================================
# Modo VOZ con wake word (siempre escuchando)
# ============================================================
def voice_loop():
    actions.ASK_USER_HANDLER = _voice_ask_user
    _print_header(f"VOZ con wake word ({WAKE_WORDS[0]})")
    _preload_models()
    tts.speak_async(f"Jarvis activo. Di {config.WAKE_WORDS[0]} para hablarme.")
    print(f"\nDi '{config.WAKE_WORDS[0]}' para activarme. Ctrl+C para salir.\n")

    try:
        while True:
            chunk = audio_io.record_chunk(config.WAKE_CHUNK_SECONDS)
            if audio_io.rms(chunk) < config.MIN_ENERGY_FOR_TRANSCRIBE:
                continue
            chunk = audio_io.normalize_audio(chunk)
            text = stt.transcribe(chunk, model_size=config.WAKE_MODEL, use_prompt=False)
            if not text:
                continue
            _log("escucho", text)

            found, tail = contains_wake_word(text)
            if not found:
                continue

            if len(tail.split()) >= 2:
                tts.ack()
                handle_command(tail)
                continue

            tts.ack()
            _log("activo", "escuchando comando...")
            command_audio = audio_io.record_until_silence()
            if command_audio.size == 0:
                _log("activo", "no se grabo nada")
                continue
            command_text = stt.transcribe(command_audio, model_size=config.COMMAND_MODEL)
            if not command_text:
                _log("activo", "transcripcion vacia (ruido)")
                continue
            handle_command(command_text)
    except KeyboardInterrupt:
        print("\nAdios.")


# ============================================================
# Modo PUSH-TO-TALK (manten una tecla para grabar)
# ============================================================
def _parse_pynput_key(name):
    """Convierte un nombre de tecla del config en un objeto de pynput."""
    from pynput import keyboard as kb
    name = (name or "").lower().strip()
    # Teclas especiales conocidas
    special = {
        "f1": kb.Key.f1, "f2": kb.Key.f2, "f3": kb.Key.f3, "f4": kb.Key.f4,
        "f5": kb.Key.f5, "f6": kb.Key.f6, "f7": kb.Key.f7, "f8": kb.Key.f8,
        "f9": kb.Key.f9, "f10": kb.Key.f10, "f11": kb.Key.f11, "f12": kb.Key.f12,
        "ctrl_r": kb.Key.ctrl_r, "ctrl_l": kb.Key.ctrl_l,
        "alt_r": kb.Key.alt_r, "alt_l": kb.Key.alt_l,
        "shift_r": kb.Key.shift_r, "shift_l": kb.Key.shift_l,
        "caps_lock": kb.Key.caps_lock,
        "pause": kb.Key.pause,
        "scroll_lock": kb.Key.scroll_lock,
        "space": kb.Key.space,
        "tab": kb.Key.tab,
    }
    if name in special:
        return special[name]
    # Letra suelta
    if len(name) == 1:
        return kb.KeyCode.from_char(name)
    raise ValueError(f"PTT_KEY desconocida: {name}")


def ptt_loop():
    """Push-to-talk: manten PTT_KEY presionada para grabar, suelta para enviar."""
    try:
        from pynput import keyboard as kb
    except ImportError:
        print("\n[ERROR] Falta la libreria pynput. Instala con:")
        print("        pip install pynput")
        return

    import sounddevice as sd

    actions.ASK_USER_HANDLER = _voice_ask_user
    _print_header(f"PUSH-TO-TALK (manten {config.PTT_KEY})")
    _preload_models()
    print(f"Manten presionada [{config.PTT_KEY.upper()}] para hablar.")
    print("Suelta cuando termines. ESC para salir.\n")
    tts.speak_async(f"Jarvis listo. Manten {config.PTT_KEY} para hablarme.")

    try:
        target = _parse_pynput_key(config.PTT_KEY)
    except ValueError as e:
        print(f"[ERROR] {e}")
        return

    state = {
        "recording": False,
        "frames": [],
        "stream": None,
        "stop": False,
    }
    state_lock = threading.Lock()

    def _audio_callback(indata, frames, time_info, status):
        if state["recording"]:
            state["frames"].append(indata.copy().flatten())

    def _start_recording():
        with state_lock:
            if state["recording"]:
                return
            state["recording"] = True
            state["frames"] = []
            try:
                state["stream"] = sd.InputStream(
                    samplerate=config.SAMPLE_RATE, channels=1,
                    dtype="float32", callback=_audio_callback,
                )
                state["stream"].start()
                tts.beep(880, 80)
                _log("ptt", "grabando...")
            except Exception as e:
                state["recording"] = False
                _log("ptt", f"error al iniciar grabacion: {e}")

    def _stop_recording_and_process():
        with state_lock:
            if not state["recording"]:
                return
            state["recording"] = False
            stream = state["stream"]
            frames = state["frames"]
            state["stream"] = None
            state["frames"] = []
        if stream is not None:
            try:
                stream.stop(); stream.close()
            except Exception:
                pass
        tts.beep(440, 60)
        if not frames:
            _log("ptt", "no se grabo nada")
            return
        audio = np.concatenate(frames).astype(np.float32)
        if audio.size < config.SAMPLE_RATE * 0.3:  # menos de 0.3s
            _log("ptt", "audio muy corto, ignorado")
            return
        audio = audio_io.normalize_audio(audio)
        text = stt.transcribe(audio, model_size=config.COMMAND_MODEL)
        if not text:
            _log("ptt", "transcripcion vacia (ruido)")
            return
        # Procesa en otro hilo para no bloquear el listener.
        threading.Thread(target=handle_command, args=(text,), daemon=True).start()

    def _is_target(key):
        try:
            return key == target
        except Exception:
            return False

    def on_press(key):
        if _is_target(key):
            _start_recording()
        elif key == kb.Key.esc:
            state["stop"] = True
            return False  # detiene el listener

    def on_release(key):
        if _is_target(key):
            _stop_recording_and_process()
        if state["stop"]:
            return False

    try:
        with kb.Listener(on_press=on_press, on_release=on_release) as listener:
            listener.join()
    except KeyboardInterrupt:
        pass
    print("\nAdios.")


# ============================================================
# Modo TEXTO (debug sin microfono)
# ============================================================
def text_loop():
    actions.ASK_USER_HANDLER = _text_ask_user
    print("Precalentando modelo LLM...")
    llm.warmup()
    print(f"Modo: {'AGENTE' if config.AGENT_MODE else 'simple'}")
    print("Listo. Escribe tu comando, 'salir' para terminar.\n")
    while True:
        try:
            cmd = input("> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not cmd:
            continue
        if cmd.lower() in ("salir", "exit", "quit"):
            break
        handle_command(cmd)


def main():
    parser = argparse.ArgumentParser(description="Jarvis - asistente local")
    parser.add_argument("--text", action="store_true",
                        help="modo texto en consola (sin microfono)")
    parser.add_argument("--ptt", action="store_true",
                        help="push-to-talk: manten una tecla para hablar")
    parser.add_argument("--simple", action="store_true",
                        help="desactiva el modo agente")
    args = parser.parse_args()
    if args.simple:
        config.AGENT_MODE = False
    if args.text:
        text_loop()
    elif args.ptt:
        ptt_loop()
    else:
        voice_loop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
