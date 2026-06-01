"""Speech-to-text con faster-whisper, con filtros anti-alucinacion.

Whisper tiene una mania conocida de "alucinar" frases cuando le pasas
silencio o ruido (muy comun: "Muchas gracias", "Suscribete al canal",
"Subtitulos por la comunidad..."). Aqui aplicamos:

  - vad_filter=True (descarta tramos sin voz)
  - no_speech_threshold (descarta segmentos con baja probabilidad de voz)
  - log_prob_threshold (descarta segmentos con baja confianza)
  - compression_ratio_threshold (detecta texto repetitivo basura)
  - filtro post-transcripcion de frases tipicas de alucinacion en español
"""

import re
import numpy as np
from faster_whisper import WhisperModel

import config


# Frases que Whisper inventa cuando le das silencio/ruido en español.
# Cualquier transcripcion que coincida (normalizada) con uno de estos
# patrones se descarta como ruido.
HALLUCINATION_PATTERNS = [
    re.compile(r"^muchas gracias\.?$", re.IGNORECASE),
    re.compile(r"^gracias por ver(.*video|.*el video)?\.?$", re.IGNORECASE),
    re.compile(r"^suscr[ií]bete( al canal)?\.?$", re.IGNORECASE),
    re.compile(r"^subt[ií]tulos? (realizados? )?por.*amara.*", re.IGNORECASE),
    re.compile(r"^subt[ií]tulos? por.*comunidad.*", re.IGNORECASE),
    re.compile(r"^\.\.\.$"),
    re.compile(r"^[¿?¡!.,\-\s]+$"),  # solo puntuacion
    re.compile(r"^(uh|um|eh|mm|hmm)\.?$", re.IGNORECASE),
    re.compile(r"^silencio\.?$", re.IGNORECASE),
    re.compile(r"^buenas (tardes|noches|dias)\.?$", re.IGNORECASE),
    re.compile(r"^[a-z]\.?$", re.IGNORECASE),  # 1 letra suelta
]


def _looks_like_hallucination(text):
    if not text:
        return True
    t = text.strip()
    if len(t) < 2:
        return True
    for pat in HALLUCINATION_PATTERNS:
        if pat.match(t):
            return True
    # Texto demasiado repetitivo (mismo caracter 5+ veces)
    if re.search(r"(.)\1{4,}", t):
        return True
    return False


_models = {}


def get_model(size):
    if size not in _models:
        print(f"[stt] Cargando modelo Whisper '{size}' ({config.WHISPER_DEVICE}/"
              f"{config.WHISPER_COMPUTE_TYPE})...")
        _models[size] = WhisperModel(
            size,
            device=config.WHISPER_DEVICE,
            compute_type=config.WHISPER_COMPUTE_TYPE,
        )
    return _models[size]


def transcribe(audio, model_size=None, language=None, vad=True, use_prompt=True):
    """Transcribe audio mono 16kHz float32. Devuelve texto o cadena vacia
    si parece alucinacion / ruido."""
    if model_size is None:
        model_size = config.COMMAND_MODEL
    if language is None:
        language = config.LANGUAGE

    if audio is None or audio.size == 0:
        return ""
    if audio.dtype != np.float32:
        audio = audio.astype(np.float32)

    model = get_model(model_size)
    segments, info = model.transcribe(
        audio,
        language=language,
        vad_filter=vad,
        vad_parameters={
            "threshold": 0.5,           # umbral de voz del VAD interno
            "min_silence_duration_ms": 400,
        },
        beam_size=1,
        condition_on_previous_text=False,
        temperature=0.0,
        no_speech_threshold=0.6,        # si no_speech_prob > esto -> ignora
        log_prob_threshold=-1.0,        # confianza minima por segmento
        compression_ratio_threshold=2.4, # detecta texto repetitivo
        initial_prompt=(
            config.WHISPER_INITIAL_PROMPT if use_prompt else None
        ),
    )

    # Construye texto pero descarta segmentos con baja confianza individual.
    parts = []
    for seg in segments:
        # faster-whisper expone no_speech_prob por segmento. Si es muy alto,
        # el segmento es probablemente ruido.
        if getattr(seg, "no_speech_prob", 0.0) > 0.7:
            continue
        if getattr(seg, "avg_logprob", 0.0) < -1.0:
            continue
        parts.append(seg.text.strip())

    text = " ".join(parts).strip()
    if _looks_like_hallucination(text):
        return ""
    return text
