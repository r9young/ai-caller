"""Mix agent.wav + ai.wav into one audio.wav for listening back."""

import wave
from pathlib import Path

import numpy as np

from app.audio.pcm import CHANNELS, SAMPLE_RATE, SAMPLE_WIDTH


def _read(path: Path) -> np.ndarray:
    with wave.open(str(path), "rb") as w:
        return np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.int32)


def mixdown(sources: list[Path], target: Path) -> None:
    tracks = [_read(p) for p in sources]
    mixed = np.zeros(max((len(t) for t in tracks), default=0), dtype=np.int32)
    for track in tracks:
        mixed[: len(track)] += track
    with wave.open(str(target), "wb") as w:
        w.setnchannels(CHANNELS)
        w.setsampwidth(SAMPLE_WIDTH)
        w.setframerate(SAMPLE_RATE)
        w.writeframes(np.clip(mixed, -32768, 32767).astype(np.int16).tobytes())
