"""Shared audio format: what OpenAI Realtime expects (16-bit signed PCM, mono, 24 kHz)."""

import numpy as np

SAMPLE_RATE = 24_000
CHANNELS = 1
SAMPLE_WIDTH = 2  # bytes per sample (int16)
DTYPE = "int16"


def frames_for_ms(ms: int, sample_rate: int = SAMPLE_RATE) -> int:
    return sample_rate * ms // 1000


def silence(n_bytes: int) -> bytes:
    return bytes(n_bytes)


def level(pcm: bytes) -> float:
    """RMS level of a PCM16 chunk, from 0.0 (silent) to 1.0 (full scale)."""
    if len(pcm) < SAMPLE_WIDTH:
        return 0.0
    samples = np.frombuffer(pcm[: len(pcm) // SAMPLE_WIDTH * SAMPLE_WIDTH], dtype=np.int16)
    return float(np.sqrt(np.mean(samples.astype(np.float64) ** 2)) / 32768.0)


def is_silent(pcm: bytes) -> bool:
    """True if the chunk is exact digital silence (what OpenAI Live sends between turns)."""
    return not pcm.strip(b"\x00")


def mix(a: bytes, b: bytes) -> bytes:
    """Add two PCM16 chunks (the shorter one is padded with silence)."""
    x = np.frombuffer(a, dtype=np.int16).astype(np.int32)
    y = np.frombuffer(b, dtype=np.int16).astype(np.int32)
    n = max(len(x), len(y))
    out = np.zeros(n, dtype=np.int32)
    out[: len(x)] += x
    out[: len(y)] += y
    return np.clip(out, -32768, 32767).astype(np.int16).tobytes()
