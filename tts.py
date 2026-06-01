"""Text-to-speech con Microsoft Edge TTS.

Genera un MP3 temporal y lo reproduce con pygame.mixer.
También expone un beep instantáneo para el acknowledgement del wake word.
"""

import asyncio
import os
import tempfile
import threading

import edge_tts
import pygame

import config

_mixer_ready = False


def _ensure_mixer() -> bool:
    global _mixer_ready
    if not _mixer_ready:
        try:
            pygame.mixer.init()
            _mixer_ready = True
        except Exception as e:
            print(f"[tts] No se pudo inicializar pygame.mixer: {e}")
            return False
    return True


def beep(freq: int = 880, duration_ms: int = 120) -> None:
    """Pitido instantáneo (Windows winsound). Cero latencia."""
    try:
        import winsound
        winsound.Beep(freq, duration_ms)
    except Exception:
        pass  # no es crítico


async def _synth_to_file(text: str, voice: str, path: str) -> None:
    communicate = edge_tts.Communicate(text=text, voice=voice)
    await communicate.save(path)


def speak(text: str, voice: str = config.TTS_VOICE) -> None:
    """Pronuncia `text` en voz alta. Bloquea hasta terminar."""
    if not text or not text.strip():
        return
    if not _ensure_mixer():
        print(f"[tts] (silencioso) {text}")
        return

    fd, path = tempfile.mkstemp(suffix=".mp3", prefix="jarvis_tts_")
    os.close(fd)
    try:
        try:
            asyncio.run(_synth_to_file(text, voice, path))
        except RuntimeError:
            loop = asyncio.new_event_loop()
            try:
                loop.run_until_complete(_synth_to_file(text, voice, path))
            finally:
                loop.close()

        if os.path.getsize(path) == 0:
            return

        pygame.mixer.music.load(path)
        pygame.mixer.music.play()
        clock = pygame.time.Clock()
        while pygame.mixer.music.get_busy():
            clock.tick(20)
        pygame.mixer.music.unload()
    except Exception as e:
        print(f"[tts] error: {e}")
    finally:
        try:
            os.remove(path)
        except OSError:
            pass


def speak_async(text: str, voice: str = config.TTS_VOICE) -> threading.Thread:
    """Habla en un hilo aparte para no bloquear la ejecución de la acción."""
    t = threading.Thread(target=speak, args=(text, voice), daemon=True)
    t.start()
    return t


def ack() -> None:
    """Aviso al usuario de que se detectó el wake word."""
    mode = getattr(config, "ACK_MODE", "beep").lower()
    if mode == "beep":
        beep()
    elif mode == "voice":
        speak("Sí, dime")
    # "none" -> nada
