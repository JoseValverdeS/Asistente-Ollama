"""Captura de audio del microfono con VAD por energia + normalizacion."""

import numpy as np
import sounddevice as sd

import config


def rms(x):
    if x.size == 0:
        return 0.0
    return float(np.sqrt(np.mean(np.square(x, dtype=np.float64))))


def normalize_audio(audio, target_rms=0.1, max_gain=8.0):
    """Sube el volumen de audios bajos para que Whisper los entienda mejor.
    No amplifica si ya esta por encima del target, ni mas de max_gain veces."""
    if audio is None or audio.size == 0:
        return audio
    current = rms(audio)
    if current < 1e-4:
        return audio  # silencio puro, no amplifiques
    gain = min(target_rms / current, max_gain)
    if gain <= 1.0:
        return audio
    out = audio * gain
    # Evita clipping
    peak = float(np.max(np.abs(out)))
    if peak > 0.98:
        out = out * (0.98 / peak)
    return out.astype(np.float32)


def record_chunk(seconds, sample_rate=None):
    sample_rate = sample_rate or config.SAMPLE_RATE
    audio = sd.rec(
        int(seconds * sample_rate),
        samplerate=sample_rate,
        channels=1,
        dtype="float32",
    )
    sd.wait()
    return audio.flatten()


def record_until_silence(
    max_seconds=None,
    silence_seconds=None,
    threshold=None,
    sample_rate=None,
    pre_speech_grace=None,
):
    max_seconds = max_seconds if max_seconds is not None else config.MAX_RECORD_SECONDS
    silence_seconds = silence_seconds if silence_seconds is not None else config.SILENCE_DURATION
    threshold = threshold if threshold is not None else config.SILENCE_THRESHOLD
    sample_rate = sample_rate or config.SAMPLE_RATE
    pre_speech_grace = pre_speech_grace if pre_speech_grace is not None else config.PRE_SPEECH_GRACE_SECONDS

    block_duration = 0.2
    block_size = int(block_duration * sample_rate)
    chunks = []
    silence_blocks = 0
    silence_blocks_needed = max(1, int(silence_seconds / block_duration))
    total_blocks = int(max_seconds / block_duration)
    speech_started = False
    pre_speech_blocks = int(pre_speech_grace / block_duration)
    # Pre-buffer: guardamos los ultimos 2 bloques antes del habla para no
    # cortar el inicio de la palabra.
    pre_buffer = []
    pre_buffer_size = 2

    with sd.InputStream(
        samplerate=sample_rate, channels=1, dtype="float32", blocksize=block_size,
    ) as stream:
        for i in range(total_blocks):
            block, _ = stream.read(block_size)
            block = block.flatten()
            energy = rms(block)

            if not speech_started:
                pre_buffer.append(block)
                if len(pre_buffer) > pre_buffer_size:
                    pre_buffer.pop(0)
                if energy > threshold:
                    speech_started = True
                    chunks.extend(pre_buffer)
                    pre_buffer = []
                elif i >= pre_speech_blocks:
                    break
            else:
                chunks.append(block)
                if energy < threshold:
                    silence_blocks += 1
                    if silence_blocks >= silence_blocks_needed:
                        break
                else:
                    silence_blocks = 0

    if not chunks:
        return np.zeros(0, dtype=np.float32)
    audio = np.concatenate(chunks).astype(np.float32)
    return normalize_audio(audio)
