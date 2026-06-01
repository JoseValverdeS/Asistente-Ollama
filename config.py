"""Configuracion global de Jarvis.

Edita estos valores para personalizar el asistente.
"""

# ---------- Wake word ----------
WAKE_WORDS = ["jarvis", "yarvis", "harvis"]

# ---------- Modelos Whisper ----------
# tiny  -> 39M  -> rapidisimo, menor precision
# base  -> 74M  -> rapido, buena precision (recomendado para wake)
# small -> 244M -> mejor precision en espanol (recomendado para comandos)
# medium-> 769M -> precision alta, lento en CPU
WAKE_MODEL = "base"
COMMAND_MODEL = "small"

LANGUAGE = "es"
WHISPER_DEVICE = "cpu"           # "cpu" o "cuda" con GPU NVIDIA
WHISPER_COMPUTE_TYPE = "int8"    # int8 (CPU) | float16 (GPU) | float32

WHISPER_INITIAL_PROMPT = (
    "Jarvis, abre, cierra, busca, reproduce, sube, baja, silencia el volumen. "
    "Calculadora, navegador, Chrome, Firefox, Edge, YouTube, Spotify, Discord, "
    "Word, Excel, PowerPoint, Outlook, Notepad, bloc de notas, configuracion, "
    "explorador, descargas, documentos, escritorio, captura de pantalla, "
    "bloquea el computador, apaga, reinicia, atajo de teclado, ejecuta, "
    "Terraria, Skyrim, Steam, Counter Strike, Bad Bunny, Kendrick Lamar."
)

# ---------- Ollama ----------
# Recomendados:
#   llama3.1:8b        -> calidad, ~3-5s/respuesta CPU
#   llama3.2:3b        -> 3x mas rapido, calidad suficiente
#   qwen2.5:3b-instruct-> bueno con JSON, ~2-3s
OLLAMA_MODEL = "llama3.2:3b"
OLLAMA_HOST = "http://localhost:11434"
OLLAMA_KEEP_ALIVE = "30m"
OLLAMA_NUM_PREDICT = 96

# ---------- Edge TTS (voz de respuesta) ----------
# Voces en espanol: es-MX-DaliaNeural, es-MX-JorgeNeural, es-ES-AlvaroNeural,
# es-ES-ElviraNeural, es-CO-GonzaloNeural, es-CO-SalomeNeural.
TTS_VOICE = "es-MX-JorgeNeural"

# Aviso al detectar wake word: "beep" | "voice" | "none"
ACK_MODE = "beep"

# ---------- Push-to-talk ----------
# Tecla que mantienes para grabar. Validos: f1..f12, ctrl_r/l, alt_r/l,
# shift_r/l, caps_lock, pause, scroll_lock, space, tab, letras sueltas.
PTT_KEY = "f9"

# ---------- Audio ----------
SAMPLE_RATE = 16000
WAKE_CHUNK_SECONDS = 2.5
SILENCE_THRESHOLD = 0.012
SILENCE_DURATION = 1.0
MAX_RECORD_SECONDS = 10
MIN_ENERGY_FOR_TRANSCRIBE = 0.012
PRE_SPEECH_GRACE_SECONDS = 4.0

# ---------- Seguridad ----------
# Si True, pedira confirmacion antes de ejecutar acciones peligrosas.
REQUIRE_CONFIRMATION = True
# Acciones que requieren confirmacion. shutdown se ejecuta DIRECTAMENTE,
# sin confirmacion (usa delay por defecto de 30s; cancela con
# "shutdown /a" o diciendo "cancela el apagado").
DANGEROUS_ACTIONS = {"shell"}

# ---------- Agente (razonamiento) ----------
AGENT_MODE = True
AGENT_MAX_STEPS = 6
