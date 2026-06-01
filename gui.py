"""GUI estilo chat para Jarvis usando CustomTkinter.

Ventana unica con:
  - Historial de mensajes (burbujas alineadas).
  - Header con indicador de estado.
  - Caja de texto + boton enviar.
  - Boton de microfono toggle (click para grabar, click otra vez para enviar).
  - Hotkey global F9 (configurable en config.PTT_KEY): manten F9 para grabar
    aunque la GUI no tenga foco; al soltar, se procesa el audio.
"""

from __future__ import annotations

import datetime as _dt
import threading
import traceback

import numpy as np
import sounddevice as sd

try:
    import customtkinter as ctk
except ImportError as e:
    print(f"[ERROR] Falta customtkinter: {e}")
    print("Instala con: pip install customtkinter")
    raise

import config
import audio_io
import stt
import tts
import llm
import actions
import agent


ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")


USER_BUBBLE = "#2563eb"
USER_TEXT = "#ffffff"
JARVIS_BUBBLE = "#1f2937"
JARVIS_TEXT = "#e5e7eb"
SYSTEM_TEXT = "#6b7280"
ACCENT_OK = "#10b981"
ACCENT_BUSY = "#f59e0b"
ACCENT_REC = "#ef4444"
ACCENT_IDLE = "#6b7280"


STATUS_LABELS = {
    "idle":    ("Listo",            ACCENT_IDLE),
    "loading": ("Cargando modelos", ACCENT_BUSY),
    "rec":     ("Grabando",         ACCENT_REC),
    "stt":     ("Transcribiendo",   ACCENT_BUSY),
    "think":   ("Pensando",         ACCENT_BUSY),
    "talk":    ("Hablando",         ACCENT_OK),
}


def _parse_pynput_key(name):
    from pynput import keyboard as kb
    name = (name or "").lower().strip()
    special = {
        "f1": kb.Key.f1, "f2": kb.Key.f2, "f3": kb.Key.f3, "f4": kb.Key.f4,
        "f5": kb.Key.f5, "f6": kb.Key.f6, "f7": kb.Key.f7, "f8": kb.Key.f8,
        "f9": kb.Key.f9, "f10": kb.Key.f10, "f11": kb.Key.f11, "f12": kb.Key.f12,
        "ctrl_r": kb.Key.ctrl_r, "ctrl_l": kb.Key.ctrl_l,
        "alt_r": kb.Key.alt_r, "alt_l": kb.Key.alt_l,
        "shift_r": kb.Key.shift_r, "shift_l": kb.Key.shift_l,
        "caps_lock": kb.Key.caps_lock, "pause": kb.Key.pause,
        "scroll_lock": kb.Key.scroll_lock,
        "space": kb.Key.space, "tab": kb.Key.tab,
    }
    if name in special:
        return special[name]
    if len(name) == 1:
        return kb.KeyCode.from_char(name)
    raise ValueError(f"PTT_KEY desconocida: {name}")


class JarvisGUI:
    def __init__(self):
        self.root = ctk.CTk()
        self.root.title("Jarvis")
        self.root.geometry("520x720")
        self.root.minsize(420, 520)

        self._recording = False
        self._rec_stream = None
        self._rec_frames = []
        self._kb_listener = None

        self._build_layout()
        self._set_status("loading")
        threading.Thread(target=self._preload, daemon=True).start()
        actions.ASK_USER_HANDLER = self._ask_user_blocking

        self.root.after(200, lambda: self._add_message(
            "jarvis",
            f"Hola Emanuel. Soy Jarvis. Escribe un comando, toca el microfono, o manten {config.PTT_KEY.upper()} para hablar."
        ))

        # Hotkey global PTT (F9 por defecto).
        self._start_global_hotkey()

        # Cierre limpio
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    # ------------------------------------------------------------
    # Hotkey global F9 (push-to-talk)
    # ------------------------------------------------------------
    def _start_global_hotkey(self):
        try:
            from pynput import keyboard as kb
        except ImportError:
            self._add_message("system", f"pynput no instalado. F9 no funcionara. Instala: pip install pynput")
            return
        try:
            target = _parse_pynput_key(config.PTT_KEY)
        except Exception as e:
            self._add_message("system", f"PTT_KEY invalido: {e}")
            return

        def is_target(key):
            try:
                return key == target
            except Exception:
                return False

        def on_press(key):
            if is_target(key) and not self._recording:
                # Iniciamos grabacion desde el hilo principal de Tk
                self.root.after(0, self._start_recording)

        def on_release(key):
            if is_target(key) and self._recording:
                self.root.after(0, self._stop_and_process)

        self._kb_listener = kb.Listener(on_press=on_press, on_release=on_release)
        self._kb_listener.daemon = True
        self._kb_listener.start()
        print(f"[gui] hotkey global {config.PTT_KEY.upper()} activo")

    def _stop_global_hotkey(self):
        if self._kb_listener is not None:
            try:
                self._kb_listener.stop()
            except Exception:
                pass
            self._kb_listener = None

    # ------------------------------------------------------------
    # Layout
    # ------------------------------------------------------------
    def _build_layout(self):
        header = ctk.CTkFrame(self.root, height=50, fg_color="#0f172a")
        header.pack(fill="x", side="top")
        header.pack_propagate(False)

        title = ctk.CTkLabel(
            header, text="JARVIS", font=ctk.CTkFont(size=18, weight="bold"),
        )
        title.pack(side="left", padx=16)

        status_box = ctk.CTkFrame(header, fg_color="transparent")
        status_box.pack(side="right", padx=12)
        self.status_dot = ctk.CTkLabel(
            status_box, text="●", font=ctk.CTkFont(size=18),
            text_color=ACCENT_IDLE, width=14,
        )
        self.status_dot.pack(side="left", padx=(0, 4))
        self.status_label = ctk.CTkLabel(
            status_box, text="Listo", font=ctk.CTkFont(size=12),
        )
        self.status_label.pack(side="left")

        self.chat = ctk.CTkScrollableFrame(self.root, fg_color="#111827")
        self.chat.pack(fill="both", expand=True, padx=8, pady=(8, 4))

        # Hint debajo de la lista de mensajes
        hint = ctk.CTkLabel(
            self.root,
            text=f"Manten {config.PTT_KEY.upper()} para hablar  ·  Click en MIC para grabar  ·  o escribe abajo",
            text_color=SYSTEM_TEXT, font=ctk.CTkFont(size=10),
        )
        hint.pack(fill="x", padx=12, pady=(0, 2))

        bar = ctk.CTkFrame(self.root, fg_color="transparent")
        bar.pack(fill="x", side="bottom", padx=8, pady=8)

        self.mic_btn = ctk.CTkButton(
            bar, text="MIC", width=60, height=44,
            font=ctk.CTkFont(size=14, weight="bold"),
            command=self._on_mic_toggle,
        )
        self.mic_btn.pack(side="left", padx=(0, 6))

        self.entry = ctk.CTkEntry(
            bar, placeholder_text="Escribe un comando...",
            height=44, font=ctk.CTkFont(size=13),
        )
        self.entry.pack(side="left", fill="x", expand=True)
        self.entry.bind("<Return>", lambda e: self._on_send())

        self.send_btn = ctk.CTkButton(
            bar, text="ENVIAR", width=80, height=44,
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self._on_send,
        )
        self.send_btn.pack(side="left", padx=(6, 0))

    # ------------------------------------------------------------
    # Estado / mensajes
    # ------------------------------------------------------------
    def _set_status(self, key):
        def apply():
            label, color = STATUS_LABELS.get(key, ("?", ACCENT_IDLE))
            try:
                self.status_dot.configure(text_color=color)
                self.status_label.configure(text=label)
            except Exception:
                pass
        self.root.after(0, apply)

    def _add_message(self, role, text):
        self.root.after(0, lambda: self._render_message(role, text))

    def _render_message(self, role, text):
        try:
            row = ctk.CTkFrame(self.chat, fg_color="transparent")
            row.pack(fill="x", pady=4, padx=4)
            if role == "user":
                b = ctk.CTkLabel(row, text=text, fg_color=USER_BUBBLE, text_color=USER_TEXT,
                                 corner_radius=14, padx=12, pady=8, justify="left",
                                 wraplength=340, anchor="w", font=ctk.CTkFont(size=13))
                b.pack(side="right", padx=(40, 0))
            elif role == "jarvis":
                b = ctk.CTkLabel(row, text=text, fg_color=JARVIS_BUBBLE, text_color=JARVIS_TEXT,
                                 corner_radius=14, padx=12, pady=8, justify="left",
                                 wraplength=340, anchor="w", font=ctk.CTkFont(size=13))
                b.pack(side="left", padx=(0, 40))
            else:
                b = ctk.CTkLabel(row, text=text, text_color=SYSTEM_TEXT, justify="left",
                                 wraplength=440, anchor="w", font=ctk.CTkFont(size=11))
                b.pack(side="left", padx=4)
            self._scroll_to_bottom()
        except Exception as e:
            print(f"[gui] error render: {e}")

    def _scroll_to_bottom(self):
        try:
            for attr in ("_parent_canvas", "_canvas", "canvas"):
                cv = getattr(self.chat, attr, None)
                if cv is not None and hasattr(cv, "yview_moveto"):
                    cv.yview_moveto(1.0)
                    return
        except Exception:
            pass

    # ------------------------------------------------------------
    # ask_user
    # ------------------------------------------------------------
    def _ask_user_blocking(self, question):
        evt = threading.Event()
        result = {"text": ""}
        def show(): self._add_message("jarvis", f"[?] {question}"); self._set_status("idle")
        def override():
            text = self.entry.get().strip()
            if not text: return
            self.entry.delete(0, "end")
            self._add_message("user", text)
            result["text"] = text
            self.send_btn.configure(command=self._on_send)
            self.entry.unbind("<Return>")
            self.entry.bind("<Return>", lambda e: self._on_send())
            evt.set()
        self.root.after(0, show)
        self.send_btn.configure(command=override)
        self.entry.unbind("<Return>")
        self.entry.bind("<Return>", lambda e: override())
        evt.wait(timeout=120)
        return result["text"]

    # ------------------------------------------------------------
    # Precarga
    # ------------------------------------------------------------
    def _preload(self):
        try:
            stt.get_model(config.WAKE_MODEL)
            if config.COMMAND_MODEL != config.WAKE_MODEL:
                stt.get_model(config.COMMAND_MODEL)
            llm.warmup()
            self._set_status("idle")
            self._add_message("system", "Modelos cargados. Listo.")
        except Exception as e:
            self._set_status("idle")
            self._add_message("system", f"Error cargando modelos: {e}")
            traceback.print_exc()

    # ------------------------------------------------------------
    # Acciones UI
    # ------------------------------------------------------------
    def _on_send(self):
        text = self.entry.get().strip()
        if not text: return
        self.entry.delete(0, "end")
        self._add_message("user", text)
        threading.Thread(target=self._process_command, args=(text,), daemon=True).start()

    def _on_mic_toggle(self):
        if not self._recording:
            self._start_recording()
        else:
            self._stop_and_process()

    def _start_recording(self):
        if self._recording:
            return
        try:
            self._rec_frames = []
            self._recording = True
            def cb(indata, frames, t, status):
                if self._recording:
                    self._rec_frames.append(indata.copy().flatten())
            self._rec_stream = sd.InputStream(
                samplerate=config.SAMPLE_RATE, channels=1,
                dtype="float32", callback=cb,
            )
            self._rec_stream.start()
            self.mic_btn.configure(text="STOP", fg_color=ACCENT_REC, hover_color="#dc2626")
            self._set_status("rec")
            tts.beep(880, 80)
        except Exception as e:
            self._recording = False
            self._add_message("system", f"Error iniciando microfono: {e}")
            traceback.print_exc()

    def _stop_and_process(self):
        if not self._recording: return
        self._recording = False
        try:
            self._rec_stream.stop(); self._rec_stream.close()
        except Exception: pass
        self._rec_stream = None
        frames = self._rec_frames; self._rec_frames = []
        self.mic_btn.configure(text="MIC", fg_color=("#3b82f6", "#1f6feb"), hover_color="#1d4ed8")
        tts.beep(440, 60)
        if not frames:
            self._set_status("idle"); return
        audio = np.concatenate(frames).astype(np.float32)
        if audio.size < config.SAMPLE_RATE * 0.3:
            self._add_message("system", "Audio muy corto, ignorado.")
            self._set_status("idle"); return
        audio = audio_io.normalize_audio(audio)
        def work():
            self._set_status("stt")
            try:
                text = stt.transcribe(audio, model_size=config.COMMAND_MODEL)
            except Exception as e:
                self._add_message("system", f"Error transcribiendo: {e}")
                self._set_status("idle"); return
            if not text:
                self._add_message("system", "No te entendi (ruido o silencio).")
                self._set_status("idle"); return
            self._add_message("user", text)
            self._process_command(text)
        threading.Thread(target=work, daemon=True).start()

    # ------------------------------------------------------------
    # Procesamiento
    # ------------------------------------------------------------
    def _process_command(self, command_text):
        if not command_text: return
        self._set_status("think")
        try:
            if not config.AGENT_MODE:
                response = llm.query(command_text)
                action = response.get("action", "respond")
                params = response.get("params", {})
                reply = response.get("reply", "")
                if reply:
                    self._add_message("jarvis", reply); self._speak(reply)
                ok, msg = actions.execute(action, params)
                if msg and ok and reply != msg:
                    self._add_message("system", f"OK: {msg}")
                self._set_status("idle"); return
            def on_log(prefix, msg):
                if prefix == "agente-plan":
                    self._add_message("system", f"[plan] {msg}")
                elif prefix == "agente-obs":
                    self._add_message("system", f"[ok] {msg}")
                elif prefix in ("agente-dup", "agente-drift", "agente-excess", "agente-loop"):
                    self._add_message("system", f"[stop] {msg}")
            result = agent.run(command_text, max_steps=config.AGENT_MAX_STEPS, on_log=on_log)
            if result.reply:
                self._add_message("jarvis", result.reply); self._speak(result.reply)
            else:
                self._add_message("jarvis", "Listo.")
        except Exception as e:
            self._add_message("system", f"Error: {e}")
            traceback.print_exc()
        self._set_status("idle")

    def _speak(self, text):
        self._set_status("talk")
        def done():
            try: tts.speak(text)
            except Exception: traceback.print_exc()
            self._set_status("idle")
        threading.Thread(target=done, daemon=True).start()

    def _on_close(self):
        self._stop_global_hotkey()
        try:
            if self._rec_stream is not None:
                self._rec_stream.stop(); self._rec_stream.close()
        except Exception: pass
        self.root.destroy()

    def run(self):
        self.root.mainloop()


def main():
    try:
        app = JarvisGUI()
        app.run()
    except Exception:
        print("\n[ERROR] Excepcion fatal en la GUI:")
        traceback.print_exc()
        input("\nPresiona ENTER para cerrar...")


if __name__ == "__main__":
    main()
